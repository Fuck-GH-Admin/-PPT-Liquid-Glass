# 旁门工具箱 · 真实自由形轮廓、分层材质编辑与外观备份

[sxx297/pangmen-toolbox](https://github.com/sxx297/pangmen-toolbox/tree/3848f972157aedb22cbe12f0042fcef3f8fac3d5) · 固定提交 `3848f972157aedb22cbe12f0042fcef3f8fac3d5` · 2026-10-14 · GPL-3.0

**源码导航**　[PowerPointBridge.cs L115-L351](https://github.com/sxx297/pangmen-toolbox/blob/3848f972157aedb22cbe12f0042fcef3f8fac3d5/features/shapes/host/PowerPointBridge.cs#L115-L351) · [PowerPointBridge.cs L355-L510](https://github.com/sxx297/pangmen-toolbox/blob/3848f972157aedb22cbe12f0042fcef3f8fac3d5/features/shapes/host/PowerPointBridge.cs#L355-L510) · [SlideCapturePackage.cs](https://github.com/sxx297/pangmen-toolbox/blob/3848f972157aedb22cbe12f0042fcef3f8fac3d5/features/shapes/host/SlideCapturePackage.cs) · [FreeformGeometry.cs](https://github.com/sxx297/pangmen-toolbox/blob/3848f972157aedb22cbe12f0042fcef3f8fac3d5/features/shapes/host/FreeformGeometry.cs) · [CaptureCache.cs](https://github.com/sxx297/pangmen-toolbox/blob/3848f972157aedb22cbe12f0042fcef3f8fac3d5/features/shapes/host/CaptureCache.cs) · [material-renderer.js L315-L376](https://github.com/sxx297/pangmen-toolbox/blob/3848f972157aedb22cbe12f0042fcef3f8fac3d5/features/shapes/prototype/material-renderer.js#L315-L376) · [material-renderer.js L431-L553](https://github.com/sxx297/pangmen-toolbox/blob/3848f972157aedb22cbe12f0042fcef3f8fac3d5/features/shapes/prototype/material-renderer.js#L431-L553) · [material-renderer.js L766-L799](https://github.com/sxx297/pangmen-toolbox/blob/3848f972157aedb22cbe12f0042fcef3f8fac3d5/features/shapes/prototype/material-renderer.js#L766-L799) · [async-renderer.js](https://github.com/sxx297/pangmen-toolbox/blob/3848f972157aedb22cbe12f0042fcef3f8fac3d5/features/shapes/prototype/async-renderer.js) · [preset-store.js](https://github.com/sxx297/pangmen-toolbox/blob/3848f972157aedb22cbe12f0042fcef3f8fac3d5/features/shapes/prototype/preset-store.js)

**研究范围**　固定版本的 Windows PowerPoint 形状效果模块、Canvas2D 材质内核和异步预览。渲染器文件头把剖面、斜率滤波、折射和边缘计算追溯到 MIT 的 @liquid-dom/core 0.1.1。它和 LiquidSlide 有共同来源。下面单列的价值在于自由形状距离精修、可组合光效层、缓存验证与失败恢复。未运行 Office，参数算例来自源码推演。

## 1. 建立可靠的快照

只接受单个自选形状或自由形状，类型值 1、5，宽高至少 2 pt。拒绝翻转、角度模 360 的绝对值超过 0.001、开启原生 3D 的对象。形状中的文字允许存在，独立文本框不在支持范围。每次捕获先清掉旧目标，创建以下状态。

| 字段 | 来源与语义 |
| --- | --- |
| token | 本次获取生成的新 GUID，下一次应用要原样回传 |
| identity | 当前演示 COM 的 IUnknown 身份值、SlideID、Shape.Id。进程内用于辨认文稿，不能持久化为跨会话身份 |
| geometry | 类型、位置、宽高、旋转、翻转、页尺寸、自选形种类和所有调整手柄值。自由形再追加节点几何 |
| materialState | 从 SEFX_META_* 与 SEFX_BACKUP 取键值，按键排序，分别带长度拼接，以 UTF-8 做 SHA-256，再 Base64 |
| settings 与 canRestore | 从分片标签读取的材质和当前页是否存在对应的原样备份 |

自由形优先读 Nodes 的种类、编辑属性与坐标。不能可靠枚举时，用 SaveCopyAs 保存临时包，通过 presentation.xml 的 SlideID 和关系定位目标页，再按形状 ID 提取几何 XML。观察模式下可用导出指纹复用上次几何。只比较外接框会漏掉不改变边界框的贝塞尔控制点改动。

捕获未命中缓存时，SaveCopyAs 到会话临时目录，提取单页副本。重写主文件的页列表和关系，移除自定义放映与节列表，循内部关系收集仍需保留的资源和内容类型。单页提取失败时回到完整副本。在后台打开副本，按两个 ID 找到同一目标，在副本里隐藏所有 ZOrderPosition 大于等于目标的形状。整页导出比例取 min(4,4096/max(页宽,页高))，实际导出宽高分别四舍五入并至少为 1。

单独恢复目标可见，改为白色不透明实心，关闭线条、阴影、发光、软边、倒影、三维，清空文字。用 Shape.Export 取透明轮廓。传给 API 的宽、高参数分别是 round(1200×页宽/形宽×0.75) 和 round(920×页高/形高×0.75)，模式 1，最小为 1。这是导出比例参数，解码得到的蒙版两边都要在 1 至 4096 范围内。无论结果如何都关闭副本并清理临时目录。

### 两套裁切坐标不能串用

设形状边界 (L,T,w,h)，全页像素与点数比为 sx、sy。背景预先清为 RGB(245,245,245)。数值按各轴分别乘 sx、sy 后在全页取样。

- **导出**用固定逻辑场景 900×720，玻璃区 (126,111.6,648,496.8)。源左上角为 (L−126w/648,T−111.6h/496.8)，源宽高为 (900w/648,720h/496.8)，高质量双三次绘制为 1800×1440。
- **面板**用等比例卡片 cw=min(648,518.4w/h)，ch=cw·h/w。视口为 (900w/cw,720h/ch)，以形状中心为中心，先绘制大图再缩到 900×720。应用时不能直接把这个预览截图裁小写回。
- 例子为 960×540 pt 的页面，卡片 324×248.4 pt。场景应在 (L−63,T−55.8) 开始，尺寸 450×360 pt，四倍导出时就是 1800×1440 px。卡片在画布内的偏移 (252,223.2) 会产生子像素，提前取整会改变细描边位置。

## 2. 缓存与并发

宿主按文稿身份和页 ID 分页，换页、强制刷新均清空。至多两项，合计上限 48 MiB，估算值为场景字节数加两倍蒙版字符串长度和两倍键长度。访问时移到队首，放不下时从队尾淘汰。缓存存整页场景及蒙版，**未存位置裁图**，所以同一普通形状平移后能用同一底图重新裁切。

缓存键只为类型 1 计算。记录形状 ID、宽高、调整手柄、类型、页尺寸、层位及母版开关。纯色背景记录可见、RGB 和透明度，其他背景导出图像再哈希。启用母版图形时还检查母版和版式。当前页只计可见且层位低于目标的对象，为其加入 ID、层位、几何、旋转以及导出图 SHA-256。任一集合超过 100 个，或验证失败，走完整捕获。首次捕获后再次计算键，一致才写缓存。注意两次键不一致只影响缓存写入，提交验证并未重新计算整个背景键。此设计也有逐个导出对象的成本。

前端需要 Worker 和 OffscreenCanvas。保持一个运行中任务、一个可覆盖的等待预览、一个导出 FIFO。导出优先，后续预览覆盖排队预览，被覆盖的请求返回 null。运行中的任务不会被直接抢占。按 Canvas 对象引用决定是否发送新图像，故修改同一画布里的像素要主动失效或换引用。回包对不上当前编号就释放位图。预览超时 30 秒，导出 120 秒，发生错误时清理 Worker 和未决请求。

## 3. 从蒙版生成抗锯齿距离场

标准材质坐标系为 600×460，另绘制 1200×920 细蒙版。工作区四周加一个空像素，以免贴边的轮廓缺少外部样本。保存 0 至 1 的覆盖率，同时用 0.5 为二值化阈值。以下 d **内正外负**，单位为标准画布像素。

1. 对每个二乘二单元，按左上、右上、右下、左下遍历边。两端落在阈值不同侧时，用 t=(0.5−a)/(b−a) 内插交点。两个交点直接连段。四个交点的鞍点情形，若左上是否在内与四角之和是否≥2 相同，连接 0–1 和 2–3，否则连接 0–3 和 1–2。把线段中点按 8×8 像素分桶。
2. 以内外两类为零代价种子分别做平方欧氏距离变换。每行、每列依次对抛物线 (x−i)²+f[i] 建下包络，再从左到右求值。种子代价为 0，其他点取足够大的有限数。对每个像素选到异类的平方距离，开根减 0.5 得 d0。
3. 当 d0<6，搜索本桶和邻近八桶，点到线段的最近点由夹到 [0,1] 的投影确定。以 1−smoothstep(4,6,d0) 为权重，把 d0 向最近段的欧氏距离混合。无候选则保留 d0。应用内外符号后除以 2。
4. 中心差分，边缘钳制，用**负**的单位梯度作朝外法线。零长度用零向量。将细图插值到标准格，保留细图供边缘复查。渲染按像素中心取样，粗距离小于 −3 跳过，小于 3 重读细距离，细距离小于 −2 再跳过。最终轮廓另用原始 Alpha 裁切。

## 4. 斜率和折射

glassPreset 的基础值为折射 70、模糊 5、厚度 85、倒角宽 B=36、色散 12、菲涅耳 42、底色 #EAF1F5 不透明度 6%、高光 80、发光 65、光源 (25,0)。具体预设会覆盖这些值。先不加装饰层，纯粹验证折射。

~~~text
u = 1 − clamp(max(d,0) / B, 0, 1)
h = sqrt(max(1 − u⁴, 0.0001))
slope = min(2 u³ / h, tan(85°))
A = mask alpha
S = blur(A × slope × outwardNormal) / blur(A)
travel = thickness + B × h
~~~

斜率只在有效倒角带和有覆盖处赋值，分母不超过 1e−6 时取零。B=0 时单独关闭斜率和折射。水平和垂直分离滤波，中心系数 0.13702282，对两侧距离 1.4584295、3.4039848、5.3518057 分别使用 0.23933733、0.1394403、0.052710965。每个非整数偏移按小数部分拆给前后两个整数点，超边界的样本跳过。最终几何边缘仍是未模糊蒙版。按 B 复用至多四个斜率场。

令 l=|S|，方向 v=S/l，nz=1/sqrt(1+l²)，np=l·nz。l 接近零则 v=0。折射控制换算为 k=0.4×refraction/100，色散量 e=(dispersion/100)×0.05/0.28。RGB 三路 IOR 为 1+k+[e,0,−e]，每路至少 1.0001。默认约为 (1.301429,1.28,1.258571)。对每路分别计算

~~~text
η = 1 / IOR
c = η·nz − sqrt(max(0,1 − η²·(1−nz²)))
rz = −η + c·nz
offset = c·np·travel / max(0.001,−rz)
sourcePoint = card.xy + (p + v·offset) × (card.w/600,card.h/460)
~~~

k 或 B 为零时 offset 直接置零。输入图要先模糊。令 b=blur/100，σ=(32b+40b²)×sourceWidth/900。缩小因子 max(1,floor(σ/4))，再按真实缩小比例修正 σ。对 Alpha 和预乘 RGB 分别做三趟可分离盒式模糊，边界扩展，再反预乘并放回原尺寸。小图 σ 记为 s，基准奇数宽 m 取不大于 sqrt(4s²+1) 的最大正奇数。前 n 趟用 m，余下用 m+2，n=clamp(round((12s²−3m²−12m−9)/(−4m−4)),0,3)。默认 1800 宽时 σ=3.4。采样每个通道用双线性。

## 5. 饰面与亮边

先绘制透射图再铺底色，按图层顺序叠最多 16 层。内阴影按本层不透明度，其余再乘全局 glow/100。轮廓层用旋转后的椭圆归一化半径平方 r² 做 exp(−1.35r²) 的空间衰减，乘 exp(−(|max(0,d)−inset|/(1.5·edgeWidth))^(5−3·blur/100))，可局部画出一段窄弧。线性加深和减淡按 max(0,底色+源色−1) 和 min(1,底色+源色) 逐通道算后做带 Alpha 混合。其他模式用 Canvas 合成。其后加颗粒，再算亮边。

将细法线在两轴以 4 个细像素半径做盒式滤波。光源将百分数映到 [−1,1]² 再单位化，方向太短时改用 (−0.7,−0.7)。方向权重 F=|N·L|³。对四个 (±0.25,±0.25)/输出倍率的子样本计算，令 D=max(d,0)。贡献为

~~~text
rim = (1−smoothstep(0,1,−d)) × (1−smoothstep(1,2,D))
a = clamp(F × (1.5−clamp(D,0,1)²),0,1) × rim
~~~

取四个 a 的平均数 m。沿法线向外 18 个标准像素另读一次背景 R，与原透射 T 按亮度 Y=0.2126r+0.7152g+0.0722b（通道归一化）决定门控 g=smoothstep(0.2,0.85,YR)·(1−smoothstep(0.35,0.85,YT))。将当前颜色向 mix(T,R,g) 混入 m·fresnel/100，再加 secondary×m×0.5×highlight/100。最后用 destination-in 套回蒙版。这个过程会偏爱外侧更亮、内侧较暗的边缘。

## 6. 应用、回滚与恢复

应用前核对 token、COM 身份、页、形状、几何、材质摘要及支持条件，检查只读状态。PNG data URL 长度不超过 33554432，解码检查签名、宽高、像素乘积及实际解码结果。参数对象序列化成 UTF-8 不超过 65536 字节，转换为十六进制，每 200 字符写到 SEFX_META_0000 等标签，最后写 SEFX_META_N。这样中文和键值大小写都能往返。预设文件是另一套机制，导入上限 200 KiB，最多 100 个自定义预设，名称 1 至 60 个字符。

- 每次写入先建立撤销项，复制并对齐当前形状，隐藏，清除材质标签。这是**本次事务备份**。
- 第一次应用另建一份隐藏原样，写 SEFX_BACKUP_KEY 和 SEFX_OWNER_ID，形状侧写 SEFX_BACKUP。若复制来的形状继承了老键但拥有不同 ID，尝试从同页同键备份复制出属于新对象的备份，再分配新键。两种备份不能合并。
- 对实际对象 Fill.UserPicture，开启填充、透明度置零，记录参数并更新当前会话的材质摘要。若失败，用本次事务备份 PickUp 后在目标 Apply，尽力恢复旧标签和选区，清理新建原样。无论成功与否都删除事务备份。
- 主动恢复时只认同时匹配备份键与拥有者 ID 的对象。PickUp/Apply 后清空材质元数据并删除原样备份，保留当前对象的文字与位置。该操作依赖宿主能复制哪些外观。隐藏备份仍会占用文稿空间。这里最终是一个换过填充的对象和隐藏备份，没有生成用户要求的原生多层组合。

## 7. 验收顺序

先用圆环验证孔洞和内外法线，再用细星形验证凹角。冻结蒙版只改高光，确认透射缓存命中。挪动下层对象但保持目标不动，确认下次捕获换键。连续发送 20 次预览，中间插一次导出，预期保留在跑任务和导出，等待预览只剩最新的。给形状连续换两次材质，中途改字并挪动，再恢复，应回到首次材质之前的外观且保留后改内容。最后复制形状、各应用一次、分别恢复，检查不会互删备份。跨页复制时如未带走隐藏备份，单靠同页搜索找不回首次外观，应记录为能力边界。

---

[返回调研目录](../README.md)
