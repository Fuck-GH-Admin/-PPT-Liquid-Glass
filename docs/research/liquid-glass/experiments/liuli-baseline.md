# LIULI 现有渲染器的三个小实验

2026-12-11，使用本仓库 [a72ebf8 的 materials.py](https://github.com/Fuck-GH-Admin/-PPT-Liquid-Glass/blob/a72ebf8e6807f8873958a9f90048290e269f7678e4ed2f3cfba753bf9a37d061/src/materials.py#L73-L168) 原文件，NumPy 2.3.5、Pillow 13.0.0、SciPy 1.17.0。测试直接调用 Python 的 Surface 构造和 frame，未修改业务逻辑。以下是实跑结果和由参数推算的辅助量，不含 WPS、PowerPoint 导出、组合或放映。

## 实验一　背景在卡片外变化，是否需要刷新

在 512×288 的 RGB 画布上放一块 (96,72,320,144) 的玻璃，背景初值各通道 36。在玻璃矩形左边插入宽 4 px、值 248 的竖条，横向空隙记为 g。两张图的玻璃矩形内背景完全相同。对输出做逐点 RGB 绝对差，忽略 Alpha<128 的像素。每格为“最大通道差 / 有差异的像素数”，通道以 8 位计。

| 预设与覆盖参数 | g=0 | g=1 | g=2 | g=4 | g=8 | g=16 | g=24 | g=32 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| crystal 默认 | 0/0 | 0/0 | 0/0 | 0/0 | 0/0 | 0/0 | 0/0 | 0/0 |
| satin 默认 | 0/0 | 0/0 | 0/0 | 0/0 | 0/0 | 0/0 | 0/0 | 0/0 |
| satin，roughness=1 | 2/281 | 1/171 | 1/85 | 1/14 | 0/0 | 0/0 | 0/0 | 0/0 |
| satin，roughness=1、ior=1 | 27/2228 | 27/2114 | 26/2002 | 25/1784 | 20/1372 | 9/650 | 2/128 | 0/0 |
| thin，roughness=0.8 | 19/1278 | 17/1180 | 15/1090 | 12/893 | 6/498 | 1/10 | 0/0 | 0/0 |

**如何解释**　当前先模糊整张背景，再根据折射点读取颜色。只追踪矩形内背景会漏掉表中有变化的情况。ior=1 使折射变为直通，用于隔离模糊扩散。thin 的正常折射路径也有同类现象。这里比较的是数值变化，不表示所有变化肉眼可见。默认预设的零值也只对特定矩形、亮度和采样相位成立。

**如何复验局部刷新**　让每种材质以整页渲染为参考，再用自己的局部缓存处理同样的条带。先要求输出一致，然后逐步缩小局部读取范围，并对斜线、旋转、贴边和动效不同相位重复。不能把最后一列的 32 px 写死为通用保护边距。参照 [KWin 重绘](../rendering/kwin.md) 与 [Theseus 补边](../native/theseus-metal-frost.md)。

## 实验二　长标题栏是否需要重新生成光学场

默认 crystal，在不带自定义蒙版的圆角框上读取 Surface.rim。右列单独按当前公式计算水平放大项在半宽处的幅度 0.036·(ior−1)·thickness·W/2，仅作尺度检查，未包括倒角位移、像素中心偏移和 Alpha。

| 输出宽高 px | 实际 rim | 水平放大项 px |
| --- | ---: | ---: |
| 320×144 | 31.68 | 2.765 |
| 660×72 | 15.84 | 5.702 |
| 1320×72 | 15.84 | 11.405 |
| 1320×144 | 31.68 | 11.405 |

同高加宽时，当前渲染器已经按短边保持倒角宽度，水平取景却会改变。若在宿主内把旧材质图横向拉长一倍，左右倒角也会被拉长一倍，这和实际重算不同。因而原生组拖动时可以跟随旧图，停稳后仍须按新宽高重新采样。参照[元素级位移图](../rendering/sohum-calibration.md)。

## 实验三　同一根细笔画，为什么接到宽面上会变样

构造 320×144 的二值遮罩。让 128×128 的白方块与一条向右的 174×6 白线相连。在细线中间读局部坐标 x=200、y=72。第二次仅删掉白方块，画布和读数位置保持不变。

| 遮罩 | 当前全局倒角宽度 | 点到边界的内距 d | 归一化进度 t |
| --- | ---: | ---: | ---: |
| 宽面连细线 | 31.68 | 2.5 | 0.07891 |
| 仅细线 | 2.25 | 2.5 | 1.00000 |

位置和内距均没变。Surface 构造函数用整张遮罩内距的**全局最大值**对短边倒角做上限约束，因此宽区会决定细区上下限。当前剖面 θ=atan(3.7·(1−t)^1.5)，t=1 时平坦，t≈0.079 时仍然陡峭。这说明“识别整块形状很薄”和“局部识别细笔画”是两个不同的能力。该实验尚未比较不同修正方案的视觉质量。

一个可试的修正是在轮廓内估计最近中轴半径，沿内距场把半径传播回所属区域，局部限制倒角宽度，再平滑宽度而保留原始覆盖率。先用细杆、圆环、带孔字形和宽窄过渡做对照。不能直接把每个像素自己的 d 当作局部半径，否则几乎所有内部点都会被错误地压成平坦中心。

## 最短复跑方式

把下列代码保存为独立临时脚本，在本仓库根目录设置 Python 模块路径指向 src 后执行，例如 Linux 下用 `PYTHONPATH=src python3 /tmp/liuli_probe.py`。脚本只生成内存图像，不写入文稿。每行数对与表格对应。

~~~python
from PIL import Image
import numpy as np
from materials import Surface, material

rect = 96, 72, 320, 144
x, y, w, h = rect


def compare(preset, opts, gap):
    a = np.full((288, 512, 3), 36, dtype=np.uint8)
    b = a.copy()
    b[:, x-gap-4:x-gap] = 248
    def draw(bg):
        return np.asarray(Surface(Image.fromarray(bg), rect,
                                  material(preset, opts)).frame(), dtype=int)
    f, g = draw(a), draw(b)
    diff = np.max(abs(f[..., :3]-g[..., :3]), axis=-1)
    diff[f[..., 3] < 128] = 0
    return int(diff.max()), int(np.count_nonzero(diff))


for name, options in [('crystal', {}), ('satin', {}), ('satin', {'roughness': 1}), ('satin', {'roughness': 1, 'ior': 1}), ('thin', {'roughness': .8})]:
    print(name, options, [compare(name, options, g) for g in [0, 1, 2, 4, 8, 16, 24, 32]])


def field(w, h):
    return Surface(Image.new('RGB', (w, h)), (0, 0, w, h), material('crystal'))


for w1, h1 in [(320,144), (660,72), (1320,72), (1320,144)]:
    s = field(w1, h1)
    print((w1,h1), round(s.rim, 3), round(.036*(s.m.ior-1)*s.m.thickness*w1/2, 3))


mask = Image.new('L', (320,144), 0)
mask.paste(255, (8,8,136,136))
mask.paste(255, (136,69,310,75))
test = Surface(Image.new('RGB', (320,144)), (0,0,320,144), material(), mask)
print('broad+thin', round(test.rim, 3), test.d[72,200], round(float(test.t[72,200]), 5))
mask.paste(0, (8,8,136,136))
test = Surface(Image.new('RGB', (320,144)), (0,0,320,144), material(), mask)
print('only thin ', round(test.rim, 3), test.d[72,200], round(float(test.t[72,200]), 5))
~~~

---

[返回调研目录](../README.md)
