# 独立数值复算与最小自检

本页把五篇报告中的关键数字放进一份可独立执行的 Python 3.9+ 脚本，仅依赖 NumPy。将代码块保存为 check_optics.py 后运行 `python3 check_optics.py`。本次在独立环境执行了以下代码。它不调用原项目、Office 或显卡驱动。Kawase 两条路径按同一双精度、钳制边界和双线性插值比较，关闭噪声、饱和度变换、色调映射和中间纹理量化。这使变量只剩半像素按哪张图计算。

## 本次输出

~~~text
Kawase 1 output sum=1.000000 center=128.500000 sigma_x=2.020726 peak=0.03190104
Kawase 1 input  sum=1.000000 center=128.000000 sigma_x=2.614065 peak=0.01920573
Kawase 3 output sum=1.000000 center=128.500000 sigma_x=9.526279 peak=0.00169299
Kawase 3 input  sum=1.000000 center=128.000000 sigma_x=11.979149 peak=0.00077210
Lens 13 14.720846 [251, 236, 205, 182, 166, 139, 130, 128, 128, 128, 5]
Ray [-0.0459818, 0.0, -0.1946424] u 0.4770091
Drei [1.51875, 1.55625, 1.59375, 1.63125]
PPLabs [(30, 697, 392), (31, 697, 392), (50, 503, 283), (100, 20, 11)]
~~~

- [Qt 示例](../rendering/dual-kawase-qt.md) 的 output 采用目标图尺寸，[KWin](../rendering/kwin.md) 的 input 采用输入图尺寸。亮点在 256×256 图像的 (128,128)，偏移参数都是 2。固定一轴，以强度加权均值为中心计算标准差，单位为原图像素。三层时约相差 26%。该值受亮点落在奇列还是偶列影响，不能换算为通用校正系数。额外检查了常量图能否保持为 1。
- [等宽透镜](../rendering/sohum-calibration.md) 的样例重建一维剖面以及水平直边上的 R 编码。此处有独立的原项目纯函数输出可对照。修改渐变剖面时，先看峰在第几格，再看量化序列。
- [Three.js](../rendering/three-transmission.md) 检查世界空间折射、单位缩放时的路径长度和水平投影方向。[Drei](../rendering/drei-transmission.md) 检查固定抖动下的蓝色折射率。[PowerPointLabs](../powerpoint/powerpointlabs.md) 检查强度到工作图像尺寸的整数映射。后三项是公式复算，未用原项目渲染帧作像素对照。

## 可运行代码

~~~python
"""Python 3 + numpy. Only numerical probes. No Office files or GPU needed."""
import math
import numpy as np


def kawase(image, target, offset, down, unit):
    h, w = image.shape
    H, W = target
    # Center of target pixel expressed in source texel coordinates.
    x = (np.arange(W) + 0.5) * w / W - 0.5
    y = (np.arange(H) + 0.5) * h / H - 0.5
    dx = 0.5 * offset * (w / W if unit == "output" else 1)
    dy = 0.5 * offset * (h / H if unit == "output" else 1)

    def axis(v, size):
        v = np.clip(v, 0, size - 1)
        a = np.floor(v).astype(int)
        return a, np.minimum(a + 1, size - 1), v - a

    def sample(i, j):
        x0, x1, ax = axis(x + i * dx, w)
        y0, y1, ay = axis(y + j * dy, h)
        row = (1 - ax) * image[:, x0] + ax * image[:, x1]
        return (1 - ay[:, None]) * row[y0] + ay[:, None] * row[y1]

    corners = sum(sample(i, j) for i in (-1, 1) for j in (-1, 1))
    if down:
        return (4 * sample(0, 0) + corners) / 8
    axial = sum(sample(i, j) for i, j in ((2, 0), (-2, 0), (0, 2), (0, -2)))
    return (axial + 2 * corners) / 12


def pyramid(image, count, offset, unit):
    sizes = [image.shape]
    for _ in range(count):
        sizes.append(tuple(x // 2 for x in sizes[-1]))
        image = kawase(image, sizes[-1], offset, True, unit)
    for size in reversed(sizes[:-1]):
        image = kawase(image, size, offset, False, unit)
    return image


def check_blur():
    for levels in (1, 3):
        for unit in ("output", "input"):
            flat = pyramid(np.ones((64, 64)), levels, 2, unit)
            assert np.max(abs(flat - 1)) < 1e-12
            impulse = np.zeros((256, 256))
            impulse[128, 128] = 1
            out = pyramid(impulse, levels, 2, unit)
            x = np.arange(256)
            mean = (out * x).sum() / out.sum()
            sigma = np.sqrt((out * (x - mean)**2).sum() / out.sum())
            print(f"Kawase {levels} {unit:6s} sum={out.sum():.6f} "
                  f"center={mean:.6f} sigma_x={sigma:.6f} peak={out.max():.8f}")


def profile(x):
    def height(u):
        return (1 - (1 - u)**4)**0.25
    l, r = max(0, x - .0001), min(1, x + .0001)
    theta = math.atan((height(r) - height(l)) / (r - l))
    n = 1.5168
    refracted = math.asin(math.sin(theta) / n)
    ci, ct = math.cos(theta), math.cos(refracted)
    rs, rp = (ci - n*ct)/(ci + n*ct), (n*ci - ct)/(n*ci + ct)
    return (.35 + height(x)) * math.tan(theta - refracted) * (1 - (rs*rs + rp*rp)/2)


def check_lens():
    values = [profile(i/255) for i in range(256)]
    peak = max(values)
    lut = (np.array(values, dtype=np.float32).astype(float) / peak).astype(np.float32)
    assert abs(peak - .5236499180416315) < 1e-9
    red = []
    for x in [0, 1, 2, 3, 4, 7, 10, 13, 14, 330, 659]:
        t = min(x+.5, 660-x-.5) / 14
        mag = np.interp(t*255, np.arange(256), lut) if t < 1 else 0
        red.append(math.floor(128 + 127 * (1 if x < 330 else -1) * mag + .5))
    assert red == [251,236,205,182,166,139,130,128,128,128,5]
    print("Lens", np.argmax(lut), round(2.008 * peak * 14, 6), red)


def check_projection():
    n = np.array([.6, 0., .8])
    i = np.array([0., 0., -1.])
    eta = 1 / 1.5
    c = n @ i
    d = .2 * (eta*i - (eta*c + math.sqrt(1 - eta**2*(1-c*c)))*n)
    assert abs(np.linalg.norm(d)-.2) < 1e-12
    print("Ray", d.round(7).tolist(), "u", round(.5 + .5*d[0], 7))
    print("Drei", [round(1.5*(1+.1*(i+.5)/4), 6) for i in range(4)])
    print("PPLabs", [(p, round((h := round(1100-10.89*(50+p//2)))*16/9), h)
                     for p in (30,31,50,100)])


if __name__ == "__main__":
    check_blur()
    check_lens()
    check_projection()
~~~

## 用于扩展的反例

将亮点移到 (127,127)，观察步长差异之外的像素相位影响。把等宽透镜的左端取样对应到右端，红通道应围绕 128 对称。将三维法线改成 (0,0,1)，中心 u 应回到 0.5。将 PPT 模糊百分比改成零时，注意上游会跳过整个模糊函数，不能直接代入表格的非零映射。

---

[返回调研目录](../README.md)
