# Three.js · 厚度、吸收、粗糙度与屏幕空间透射

[mrdoob/three.js](https://github.com/mrdoob/three.js/tree/ab9d9c0d294a0c6dcd615af0fa552e56b60fc717) · 固定提交 `ab9d9c0d294a0c6dcd615af0fa552e56b60fc717` · 2026-12-10 · MIT

**源码导航**　[MeshPhysicalMaterial.js](https://github.com/mrdoob/three.js/blob/ab9d9c0d294a0c6dcd615af0fa552e56b60fc717/src/materials/MeshPhysicalMaterial.js) · [WebGLRenderer.js L2026-L2149](https://github.com/mrdoob/three.js/blob/ab9d9c0d294a0c6dcd615af0fa552e56b60fc717/src/renderers/WebGLRenderer.js#L2026-L2149) · [transmission_pars_fragment.glsl.js](https://github.com/mrdoob/three.js/blob/ab9d9c0d294a0c6dcd615af0fa552e56b60fc717/src/renderers/shaders/ShaderChunk/transmission_pars_fragment.glsl.js) · [transmission_fragment.glsl.js](https://github.com/mrdoob/three.js/blob/ab9d9c0d294a0c6dcd615af0fa552e56b60fc717/src/renderers/shaders/ShaderChunk/transmission_fragment.glsl.js) · [lights_physical_fragment.glsl.js](https://github.com/mrdoob/three.js/blob/ab9d9c0d294a0c6dcd615af0fa552e56b60fc717/src/renderers/shaders/ShaderChunk/lights_physical_fragment.glsl.js) · [lights_physical_pars_fragment.glsl.js L448-L454](https://github.com/mrdoob/three.js/blob/ab9d9c0d294a0c6dcd615af0fa552e56b60fc717/src/renderers/shaders/ShaderChunk/lights_physical_pars_fragment.glsl.js#L448-L454) · [generateDFGLUT.js L12-L206](https://github.com/mrdoob/three.js/blob/ab9d9c0d294a0c6dcd615af0fa552e56b60fc717/utils/generateDFGLUT.js#L12-L206) · [meshphysical.glsl.js L204-L225](https://github.com/mrdoob/three.js/blob/ab9d9c0d294a0c6dcd615af0fa552e56b60fc717/src/renderers/shaders/ShaderLib/meshphysical.glsl.js#L204-L225) · [opaque_fragment.glsl.js](https://github.com/mrdoob/three.js/blob/ab9d9c0d294a0c6dcd615af0fa552e56b60fc717/src/renderers/shaders/ShaderChunk/opaque_fragment.glsl.js)

**复现目标**　在一块带曲面边缘的透明网格下放棋盘格和带方向的彩条，让折射位置、雾度、厚度色和反射分开可控。固定 dev 提交的 WebGLRenderer / MeshPhysicalMaterial 分支，不涵盖 TSL、路径追踪或所有照明模型。以下以线性 RGB 推导，未执行 WebGL 帧捕获。

## 一、最小场景与资源

镜头朝 −Z，看向原点，卡片表面法线朝 +Z，黑白棋盘在卡片后面。卡片中央需平坦，边缘需有连续变化的法线。只有平面且正视时，增加厚度未必能看到横向偏移。建议起始测试 metalness=0，透射 τ=1，基色白，IOR=1.5，厚度 0.2 世界单位，roughness=0.1，环境灰色。上述测试值刻意开启效果。原始物理材质初值是 transmission=0、thickness=0、ior=1.5、dispersion=0、衰减距离无穷、衰减色白。

1. 收集透射对象，若列表非空，先进入 renderTransmissionPass。按相机 ID 维护离屏目标，尺寸是活动视口乘 transmissionResolutionScale（初值 1）。可用时选半浮点，否则无符号字节。生成 mipmap，缩小用线性三线性过滤，多采样数取 max(4,设备 samples)。
2. 保存原目标、活动立方图面、mip 层、清屏和相机视口等状态。切换到离屏目标，清除并画场景背景，暂时关闭色调映射，屏蔽相机的局部视口覆盖，更新光照并绘制不透明对象。解析多采样，再生成缩小金字塔。
3. 当缺少 WEBGL_multisampled_render_to_texture 扩展，遍历层掩码符合的双面透射项，暂时改用背面绘制，恢复每项材质方向和更新标记。若有背面绘制再解析并更新 mip。恢复之前的目标、视口和色调映射等状态。
4. 主画面绘制透射对象时，着色器读上述缓冲，不就地读写当前输出。普通透明项和多层透射递归关系不在这张不透明底图里。边缘采样、互相遮挡、屏幕之外的背景信息是此方法的局限。

## 二、从输入材质到偏折向量

透射贴图取 R 乘 τ，厚度贴图取 G 乘基础厚度 t，各自使用自己的 UV。漫反射贡献 C=底色×(1−金属度)。用未扰动法线对屏幕 x、y 求导，对六个绝对值取最大为几何粗糙度 g。有效粗糙度 r=min(1,max(roughnessFactor,0.045)+g)。先在世界空间构造像素位置 P、指向相机的单位向量 V 和由观察空间转回的单位法线 N。

设 I=−V，η=1/n，c=N·I。折射方向由 Snell 关系给出，使用与 GLSL refract 一致的约定。

~~~text
k = 1 − η² (1 − c²)
U = η I − (η c + sqrt(k)) N
s = (length(M.column0.xyz),length(M.column1.xyz),length(M.column2.xyz))
D = normalize(U) ⊙ s × t
E = P + D
clip = Projection × View × (E,1)
uv = 0.5 × (clip.xy / clip.w + 1)
~~~

⊙ 为分量乘法。GLSL 在 k<0 时给零向量，后续归一化无可靠方向，独立实现应单独约定全反射分支。默认镜头从空气进入 n≥1 时上述 k 非负。这里沿折射方向走给定步长后投影到二维，省去了求第二个曲面交点、追踪出射光和在背景上求交的过程。非均匀缩放会直接影响 D 的方向和长度。

**核对符号**　取 N=(0.6,0,0.8)、V=(0,0,1)、n=1.5，单位模型缩放，t=0.2。得到 c=−0.8，k=0.84，D 约 (−0.04598,0,−0.19464)。正交投影左右界为 ±1，P 在中心时 u 约 0.47701。若得到 0.52299，应检查 V 的方向和法线朝向。图像原点在左上时还需明确翻转 y 的环节。

## 三、用多分辨率纹理表达磨砂

令 W 为离屏目标宽度，lod=log₂(W)·r·clamp(2n−2,0,1)。所以 n=1 时粗糙度不会抬高 lod，n≥1.5 时 IOR 的这一影响饱和。W=1024、r=0.25、n=1.25 时 lod=1.25，取第 1、2 层按 0.75 和 0.25 混合。原函数分别读取 int(lod) 和 int(lod+1) 层的大小，采样层由 floor 和 ceil 指定。整数 lod 时后一项权重为零。移植时考虑将索引限制在已生成的实际层数内。

每层用四次硬件双线性采样模拟双三次 B 样条。对每个轴，尺寸记 S，q=uv·S+0.5，j=floor(q)，a=fract(q)。四个核权重为

~~~text
w0 = (1−a)³ / 6
w1 = (3a³−6a²+4) / 6
w2 = (−3a³+3a²+3a+1) / 6
w3 = a³ / 6
g0 = w0+w1              g1 = w2+w3
h0 = −1 + w1/g0         h1 = 1 + w3/g1
p0 = (j+h0−0.5)/S       p1 = (j+h1−0.5)/S
~~~

在两轴的 p0、p1 笛卡尔积处读四次，权重为对应的 gx·gy。两层结果按 lod 小数部分混合。a=0.5 时权重 (1,23,23,1)/48，两组权重均为 0.5，可用恒定色、单脉冲或单向梯度检查中心偏差。

## 四、不同颜色走不同的路

开启色散时令 δ=(n−1)×0.025×dispersion，三通道 IOR 取 n−δ、n、n+δ。每路独立计算 D、uv、lod 和透射图读数，仅抽取本路分量。背景 Alpha 按三路均值处理。该快照的 GLSL 在色散分支中直接对 transmittedLight.a 使用累加，局部声明处未显式赋零。重写时建议显式清零，避免依赖未初始化量。关闭色散只计算一次路径。

给定线性衰减颜色 A 和衰减距离 dₐ，每路透过比例 T=C·exp(log(A)·|D|/dₐ)。当 dₐ 无穷，T=C。若 dₐ 有限，应测试正距离和非零颜色，避免 log(0) 与 0 相乘带来的不定值。例如 dₐ=0.1、|D|=0.2、C 为白、A=(0.8,0.9,1)，得到 T=(0.64,0.81,1)。厚度加倍使衰减按幂次增加。

## 五、如何复原反射分配表

这版 EnvironmentBRDF 在二维查找表上读 (r,clamp(N·V,0,1)) 的 RG 两值 (a,b)，F=specularColorBlended·a+specularF90·b。非金属、镜面颜色白、镜面强度 1 时，前者为 ((n−1)/(n+1))²，后者为 1。n=1.5 的法向基础反射率为 0.04。为避免依赖外部贴图，可按 generateDFGLUT 的目标重建。

1. 生成 16×16 表，横纵坐标均按 (i+0.5)/16 采样，分别记 r 和 v。取 N=(0,0,1)、V=(sqrt(1−v²),0,v)。每格积累 4096 个 Hammersley 样本，序号 j 从 0 开始。第一维 j/4096，第二维 f 为 j 的 32 位倒序除以 2³²。
2. 方位角 2πj/4096，cosθ=sqrt((1−f)/(1+(r⁴−1)f))。由球坐标构造半程向量，局部基为叉乘 (1,0,0) 与 N 得切线，再用 N 叉乘切线得副切线。将半程向量转到此基并单位化为 H。令 L=normalize(2(V·H)H−V)。
3. 取 l=max(L.z,0)、h=max(H.z,0)、m=max(V·H,0)。仅 l>0 时累计。G=0.5/(l·sqrt(v²(1−r⁴)+r⁴)+v·sqrt(l²(1−r⁴)+r⁴))，权重 q=G·m·l/h。累计两项 (1−(1−m)⁵)·q 和 (1−m)⁵·q，结束分别乘 4/4096，存为半浮点，运行时线性过滤。

## 六、合成与验收

令背景采样为 B，透射颜色为 (1−F)⊙T⊙B.rgb，透射 Alpha 为 1−(1−B.a)·mean(T)。原漫反射与透射颜色按 τ 混合，材质 Alpha 再乘 mix(1,透射 Alpha,τ)。镜面项和自发光在漫反射替换后添加，后续还有可选的绒面或清漆。最后统一色调映射与输出编码。若将整个材质直接乘低不透明度，高光会一起消失。

分三次排错。先让法线恒定、厚度零且 n=1，检查 uv 与输入相同。然后只启用曲面和厚度，验证黑白线偏折方向。最后改粗糙度、衰减距离和色散，分别检查频率、透射率和 RGB 落点。将两个玻璃网格前后叠放可验证共享底图的局限。图中的文字若需要完全清晰，应在材质合成后单独放置。

---

[返回调研目录](../README.md)
