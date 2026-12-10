# Drei · 多次采样的毛玻璃、流动法线与可见背面

[pmndrs/drei](https://github.com/pmndrs/drei/tree/cde4f6aedb2a8a2cc22ea6b6b5209ce4dca3d823) · 固定提交 `cde4f6aedb2a8a2cc22ea6b6b5209ce4dca3d823` · 2026-12-03 · MIT

**源码导航**　[MeshTransmissionMaterial.tsx L105-L201](https://github.com/pmndrs/drei/blob/cde4f6aedb2a8a2cc22ea6b6b5209ce4dca3d823/src/core/MeshTransmissionMaterial.tsx#L105-L201) · [MeshTransmissionMaterial.tsx L202-L305](https://github.com/pmndrs/drei/blob/cde4f6aedb2a8a2cc22ea6b6b5209ce4dca3d823/src/core/MeshTransmissionMaterial.tsx#L202-L305) · [MeshTransmissionMaterial.tsx L307-L385](https://github.com/pmndrs/drei/blob/cde4f6aedb2a8a2cc22ea6b6b5209ce4dca3d823/src/core/MeshTransmissionMaterial.tsx#L307-L385) · [MeshTransmissionMaterial.tsx L401-L510](https://github.com/pmndrs/drei/blob/cde4f6aedb2a8a2cc22ea6b6b5209ce4dca3d823/src/core/MeshTransmissionMaterial.tsx#L401-L510) · [mesh-transmission-material.mdx](https://github.com/pmndrs/drei/blob/cde4f6aedb2a8a2cc22ea6b6b5209ce4dca3d823/docs/shaders/mesh-transmission-material.mdx) · [package.json](https://github.com/pmndrs/drei/blob/cde4f6aedb2a8a2cc22ea6b6b5209ce4dca3d823/package.json)

**复现对象**　React Three Fiber 组件 MeshTransmissionMaterial。目标是将一块透明几何体的前后表面分开渲染，用可控样本数实现模糊、色散与黏稠变形。本文按源码推导，未运行 WebGL。它通过 onBeforeCompile 替换 Three.js 的着色器片段，对底层着色器名称与材质结构有版本依赖。package.json 的开发依赖为 three ^0.159.0，不能直接把别的提交中的材质字段拼进来。

## 1. 两个透射开关

内部继承物理材质。在使用局部缓冲时将引擎看到的 transmission 设为 0，使引擎跳过普通透射缓冲，而真正透射量存在 _transmission，着色器自定义 USE_TRANSMISSION。开启 transmissionSampler 则设 USE_SAMPLER，使用引擎的共享透射缓冲，原生 transmission 也会被设为指定数值。

| 运行分支 | 背景来源 | 额外场景绘制 | 可见性 |
| --- | --- | --- | --- |
| 默认 | 本实例的 fboMain | 每帧一次 | 隐去自身后看其他场景对象 |
| backside=true | 先 fboBack 再 fboMain | 每帧两次 | 第二次包含自己的背面 |
| 外部 buffer | 父级传入纹理 | 组件本身不再自动绘制该纹理 | 由提供者控制排除项和刷新 |
| transmissionSampler | 引擎共享透射图 | 引擎统一管理 | 受引擎收集范围约束，不能指望透过它任意看到别的透明表面 |

使用多个玻璃对象时，每个本地缓冲都要绘场景，其他玻璃可能仍读上一轮的局部纹理。它不是多层精确递归光线追踪。若给多个对象共享同一外部缓冲，成本更低，但先明确哪些玻璃被排除、哪些应该出现在后面的成像中。

## 2. 每帧状态机

外层组件默认 samples=10，内层类构造参数和部分注释是 6。应看实际传给 args 的外层值。默认正面、backside=false、透射 1、厚度和背面厚度都为 0，背面环境强度 1。内层定义色差 0.05、粗糙度 0、anisotropicBlur=0.1、扭曲 0、扭曲空间尺度 0.5、时间系数 0。外层会用 anisotropicBlur 或兼容属性 anisotropy 传值。复现时把这些参数写明，避免受绑定层默认值影响。

1. 初始化两个离屏帧缓冲。主缓冲按 resolution，背面优先 backsideResolution，未给则沿用主尺寸。每帧把 elapsedTime 写到 time。
2. 仅当材质正在用自己的主缓冲且未开共享取样器时，检查父 Mesh、材质可见性与真实透射量。无有效目标则不重绘离屏图。
3. 保存场景背景、色调映射和环境强度。关闭色调映射，若指定了替代背景则暂时使用。把父网格材质替换为丢弃片元的材质，避免读到自己的前一帧。
4. 若有背面，先向 fboBack 绘制隐藏了自己的场景，再将父网格恢复为本材质，采样 fboBack，改用 backsideThickness、BackSide、背面环境强度，必要时标记重编译。
5. 向 fboMain 绘制。背面模式下这张图含背面，普通模式下这张图仅含移除自己的背景。改回本材质、正常厚度、原渲染面与主缓冲纹理，恢复背景和环境强度。原实现结束时把渲染目标设为 null，再恢复色调映射。若移入嵌套离屏流程，应另存上级目标及异常恢复路径。
6. 交由正常场景绘制前面。测试时可分别导出两张缓冲，先确认背面图没有本体，前面采样图有背面，最后再调光学参数。

## 3. 可重复的像素随机数

采样序列用当前片元的屏幕坐标和从 0 递增的浮点种子，不直接把时间作为随机种子。要复刻点状纹理，使用 32 位无符号整数，所有加法与移位在 32 位取模。将三个浮点量的位模式记为 x、y、z。单个 hash 从 u 开始，依次执行加自身左移 10 位、异或自身右移 6 位、加自身左移 3 位、异或自身右移 11 位、加自身左移 15 位。三元结果为 hash(x xor hash(y) xor hash(z))。取低 23 位，与 0x3F800000 按位或，重新解释为浮点数后减 1，得到 [0,1) 随机数。

片元先消耗一次随机数 ξ，整个循环共用。样本编号 i 从 0 到 N−1，进度 p=(i+ξ)/N，每个区间一个样本。设 r 为 roughnessFactor，a 为各向异性模糊控制，t 为未乘贴图的基础厚度，tₘ=t×厚度图绿色分量，无贴图时为 t。

~~~text
smear = t × max(r^0.33, a)
ti = tₘ + p × smear
~~~

这个参数在本分支主要控制取样厚度的变化范围，没有指定切线方向的拉伸矩阵。即便厚度图使某点 tₘ=0，基础厚度仍可影响 smear。若 r>0，再取三个随机量减 0.5 组成方向并归一化，第四个随机量 raised=rand()^0.33，样本法线为 normalize(N₀+2r²·raised·方向+扭曲向量)。r=0 时直接用 normalize(N₀+扭曲向量)。屏幕上的同一像素通常使用稳定的样本序列，移动的物体则会跨过不同噪声位置。

## 4. 让扭曲连续流动

令世界位置为 P，s 为 distortionScale，T=(time,−time,−time)·temporalDistortion。依次评估噪声函数 H(P.xyz·s+T)、H(P.zxy·s−T)、H(P.yxz·s+T)，三分量组成的向量乘 distortion。每个分量用四个频率 1、2、4、8 的三维单纯形噪声加权，权重 0.5333333、0.2666667、0.1333333、0.0666667。扭曲不大于 0 时整段跳过。只改变 time 而 temporalDistortion=0 时，这部分静止。

单频噪声可按下列过程独立生成。记 a 为输入三维坐标，向量中的标量按广播处理。

- 使用 F=0.3333333、G=0.1666667，将 s=floor(a+sum(a)·F)，x=a−s+sum(s)·G。对 x−x.yzx 逐项取非负为 1 的阶跃 e，i₁=e·(1−e.zxy)，i₂=1−e.zxy·(1−e)。这里乘法按分量。
- 四个角的相对偏移是 x、x−i₁+G、x−i₂+2G、x−1+3G。相应整数坐标为 s、s+i₁、s+i₂、s+1。
- 对各角坐标 c 计算 j=4096·sin(dot(c,(17,59.4,15)))。向量 z 取 fract(512j)，j 除 8 后生成 x，再除 8 后生成 y，三者各减 0.5 得伪随机梯度。
- 角偏移记 v，累计 max(0.6−v·v,0)⁴·dot(梯度,v)，最终乘 52。

## 5. 透射采样与合成

从世界表面 P 指向相机得单位向量 V。模型矩阵前三列 xyz 的长度组成分量缩放向量 S。每个样本用其法线 Nᵢ 求一次 EnvironmentBRDF 的 F，使用底层物理材质的镜面色、F90 和有效粗糙度。然后计算透射路径。

~~~text
D = normalize(refract(−V,Nᵢ,1/nᵢ)) × ti ⊙ S
clip = projection × view × (P+D,1)
uv = (clip.xy / clip.w + 1) / 2
B = readBackground(uv)
Q = (1−F) ⊙ B.rgb ⊙ diffuseColor ⊙ attenuation
~~~

有限衰减距离 d 时 attenuation=exp(log(attenuationColor)×length(D)/d)，无穷距离取白。自备缓冲直接读二维贴图。共享采样器使用 log₂(纹理宽)×材质粗糙度×clamp(2nᵢ−2,0,1) 作显式 lod 或后备偏置。这里扰动半径使用 r，读共享贴图用的是着色器中的 material.roughness，二者应分开。

色差参数 c 为零时，每次取一份 RGB。非零时三次计算 Q，分别只取 R、G、B，使用的折射率是 n、n(1+c·p)、n(1+2c·p)。这是相对红色逐步偏离的模型。累加后除以样本数，按 _transmission 乘透射图红色分量与原漫反射混合。此处没有用三个通道的 Alpha 去重算最终不透明度。表面镜面项继续由物理材质处理。

## 6. 数值探针

固定 ξ=0.5、N=4、t=2、r=0、a=0.1、n=1.5、c=0.05，无贴图。表中是独立推算值，便于隔离 GPU 随机序列。

| i | p | ti | 绿色折射率 | 蓝色折射率 |
| --- | ---: | ---: | ---: | ---: |
| 0 | 0.125 | 2.025 | 1.509375 | 1.51875 |
| 1 | 0.375 | 2.075 | 1.528125 | 1.55625 |
| 2 | 0.625 | 2.125 | 1.546875 | 1.59375 |
| 3 | 0.875 | 2.175 | 1.565625 | 1.63125 |

先让 a、r、c、distortion 都为零，检查 1 次与 10 次采样是否同色。再逐项恢复，色差开启后每像素从 N 次透射读数增至 3N 次，不含环境光、背面和降采样开销。降低离屏纹理分辨率只能减轻部分成本。测试带文字的卡片时把原生文字留到最后，单独看背面重复、屏幕边缘拖色与移动颗粒。这个分支适合观察厚度随机化和前后表面分工，不能单凭它推断静态办公文档的播放能力。

---

[返回调研目录](../README.md)
