# 《初雪藏秋》：从第一视角分镜到逐帧验收

本教程和 `scripts/` 可以独立于聊天助手使用。它复现的是 [Zambrini / Squirrel View 的指定版本](https://github.com/Zambrini/squirrel-view-opus-5-6/tree/58a137cf65fce8c2e81041c948b04234eba3e2e8) 的**改编版**，上游版权 © 2026 Zambrini，MIT。原作创造了森林、运动、镜头和后期的主体。此版改动包括秋叶、光照、腾空时的凝视和侧倾、落叶与储粮布局、景深落雪、5.2 实例化适配、断点控制和成片检查。保留来源和 LICENSE。工程不包含声音生成环节。

## 1 · 先决定镜头想让观众看到什么

以[九段分镜](TREATMENT.md)为基础，先填写四项：**眼睛在哪里、注视什么、什么东西在前景与环境接触、观众如何判断速度或高度**。比如 8 秒俯瞰是为 9.6 秒起跳建立高度差；慢动作时不只放慢镜头，落叶和雪也应随场景时间一起变慢；17.3 秒后转动果壳，手指必须与果实同步而不能漂移。

复用方式：先跑样例建立基线，再一次只改一个变量，对照同帧。纯配色版保留动作；改运镜时检查视线和前爪；改树枝位置时同步改解析表面、动作路径和爪部着点。换成飞鸟、猫等需要重新实现步态、形体、尺度和视线，不是改一个名字。

## 2 · 创建隔离工作目录

已验证 Mac + Apple Silicon + Metal，Blender 5.2.1、CPython 3.12、uv、FFmpeg / FFprobe（需要 libx264）。先接电并预留至少 25 GB 空间。`caffeinate -i` 可以防止空闲睡眠，不能保证合盖后继续渲染。首次安装需要网络，渲染本身不需要模型 API。

从仓库根目录运行下面的命令块；若使用已安装的 Skill，把 `S` 改成实际 Skill 目录。不要在当前片的 `build` 上覆盖另一个版本。

```bash
S="$PWD/skills/blender-pov-film"
WORK="$HOME/Movies/AmberLeap-demo"
mkdir -p "$HOME/Movies"
mkdir "$WORK" && cp -R "$S/scripts/src" "$S/scripts/"*.sh "$S/scripts/"*.py "$S/scripts/requirements.txt" "$S/LICENSE" "$S/references/TREATMENT.md" "$WORK/" && cd "$WORK"
```

只有上述命令成功，才在该工作目录继续。先检查源码和来源，再执行：

```bash
bash run.sh init
ffmpeg -hide_banner -h encoder=libx264
```

若 `blender` 不在 PATH 且使用默认 macOS 安装位置，可在当前终端运行 `export PATH="/Applications/Blender.app/Contents/MacOS:$PATH"`。`init` 要求输出 Metal 设备名、Python deps OK。脚本显式指定 `uv pip --python` 指向工作目录的解释器；外部 Python 用 NumPy / SciPy / scikit-image 做资产、Numba / OpenCV / OpenEXR 做后期，Blender 自带的 Python 才负责 `bpy`、OpenImageIO 和 PyOpenColorIO。两者不可混用。

## 3 · 做出深秋，而不是只给镜头套一个滤镜

|目标|入口|做法与核对点|
|---|---|---|
|秋叶分层|`src/tex_leaf.py` 的 `ST` 和 `cell`|前四格改成琥珀、红褐、橄榄和橙黄，保留主脉、虫斑、边缘与枯叶。看 `build/tex/_prev_leaf.png`。|
|冷暖分离|`src/scene.py` 的 `Film`、`src/air.py`|示例 `sun=8.6`、`sky=.275`、`haze(beta=.013)`。近处暖日照、远处偏冷，检查轮廓是否还分得清。|
|有重量的视线|`src/film.py` 的 `part1`、`part2`、`part3`|先定位置再看目标，腾空时改变偏航和侧倾；查看 `report` 的速度、每帧转角、最近距离和前爪可见范围。极端值回看前后几帧。|
|可重复的物件布局|`src/scene.py` 的 `Leaves`、`assets.sh`|空中叶片种子 151，巢内使用种子 23 和 13 枚橡果。看 `geo_pile.py` 报告的最终落点与视线间距，必要时换种子并同步文件名。|
|初雪|`src/post.py` 的 `Flurry`|世界坐标、与动作一致的时钟、深度遮挡，详见第 6 节。|

先定稿再运行资产阶段。松鼠控制器将 `src` 的场景源码（排除后期 `post.py`、`weather.py` 及独立飞鸟模块 `bird_*.py`）、`assets.sh`、依赖清单及 Blender 版本纳入 `build/scene.sha256`。它可阻止常见跨版本混帧，但不校验手动替换的网格和纹理。只做天气后期时，若需迁移已有未签名工件，先核对原场景、轨迹生成器、Blender 版本、资产和渲染设置与副本一致，在空目录建立签名后导入完整的一套工件；不能证实来源一致就重新渲染，不要把此过程用作给未知缓存补签名。

## 4 · 生成场景与动作数据

```bash
caffeinate -i bash run.sh assets
bash run.sh status
```

`assets.sh` 执行的依赖顺序是：

1. 并行生成树皮高度场 → 树干、树洞、出发枝和落点枝；叶脉图集与腐殖土 → 地形、落叶、蕨类、苔藓、蘑菇、橡果和枝屑；远景林木与近景树梢；前爪皮肤和毛根。`lut.py` 从 Blender 的色彩配置导出 AgX 查找表。
2. 等所有几何生产者成功，才让 `geo_pile.py` 以刚体模拟决定果堆布局。最后一枚是角色要放进去的橡果，最终位置会反过来影响目光和爪子。
3. `film.py` 根据几何烘焙 `build/track.npz`。每帧有三个快门时刻；眼睛、旋转、焦点、眼睑、场景时间、双爪姿态和道具共享时间轴。`audit.py` 检查轨迹形状和有限值。
4. `sunmap.py` 从太阳方向渲染洞口的深度贴图，`sunmap_axes.npz` 存投影坐标。后期用它决定洞里哪些尘埃照得到光。

**通过标准：** `status` 能读到轨迹、纹理、网格和日照文件；初次运行应看到 `EXR 0/881` 和 `lid closures 19`。这里是图像需求数，不是已经少了 19 帧。

## 5 · 两次试拍，解决不同问题

```bash
caffeinate -i bash run.sh look
caffeinate -i bash run.sh proof
```

第一轮看 `build/look.jpg` 和 `build/test/*.png`。六张来自真实生产分辨率，编号从零开始：60 看洞口，165 看奔跑，310 看跳跃，600 看爪与果壳，690 看天空，843 看归巢。单帧适合查曝光、构图和物件接触，不能判断抖动和闪烁。

第二轮看 `build/proof.mp4`。控制器准备 0–83 帧范围内所有非闭眼 EXR，后期只输出 0–80 帧，即 81 帧 / 2.7 秒。多出的三帧给时域滤波作前向参考，避免最后一帧因邻帧缺失而误判。样片 PNG 放在 `build/proof/`，不混入正式序列。闭眼是设计动作，不是丢帧。

需要检查其他高风险动作时可在**无其他任务运行**、已验证资产与场景签名的副本中渲染短区间，例如捧果：

```bash
CYCLES_METAL_GROW_PERCENT=0 FILM_SCALE=100 LOT=50 blender -b --factory-startup --python-exit-code 1 -P src/render.py -- "$PWD/build/exr" 567 603 1 0
.venv/bin/python src/post.py build/exr build/grip 570 600 1 4
ffmpeg -v error -n -framerate 30 -start_number 570 -i build/grip/p%04d.png -frames:v 31 -an -c:v libx264 -crf 17 -pix_fmt yuv420p build/grip.mp4
```

低层命令绕过写锁与场景签名；有非零退出码时先停下，不要直接压制。若要调整相机、灯光或网格，回到第 2 步建立新版本。只改 `post.py` 的雪量或调色，可以复用线性 EXR，重跑 `look`、`proof` 和 `render`。

<a id="weather"></a>

## 6 · 天气与光色：先比较，再选择

完成 `init`、`assets` 后，在工作目录运行。**比较预设**和**给主片选天气**是两件不同的事。

```bash
caffeinate -i bash run.sh compare  # 仅需比较时运行
bash run.sh weather rain --wind 1.2 --fog .02 --density 1.2 --seed 72
bash run.sh weather show           # 复核工作目录的 weather.json
caffeinate -i bash run.sh look     # 查看当前参数的六张成片尺寸样帧
.venv/bin/python -m unittest -v test_weather test_workflow
```

`compare` 分两批补齐第 279–374 帧所需的 EXR，校验尺寸、通道和有限值。前后三帧给时域降噪作参考；取 282–371 帧生成 `build/weather.mp4`（1920×864、30 fps、3 秒、无声）和第 310 帧的 `build/weather.jpg`。六格共用同一帧的相机、深度、时域降噪、光柱和尘埃，分别加入天气，再各自执行调色。为了加速对照，线性色彩先缩到 960×540，深度用最近邻缩放，再输出每格 640×360；它不是六路 1080p 母片。为 Numba 的 `NUMBA_CACHE_DIR` 分开代理/母版分辨率和导入/工作进程：镜头常量会固化到编译缓存，从命令行 `spawn` 的缓存也可能引用导入环境中不存在的 `__mp_main__`。修改缓存路由后，在独立副本连续跑「多进程合成一小段 → 单帧导入与测试 → 再合成同一小段」，要求重复帧一致。成片仍使用全分辨率 EXR。

比较片自动核对编码、帧数、解码、六格运动与两两画面差异，计算时排除字幕条。仍要目视看前爪、落点和枝叶遮挡。`compare` 总是比较内置参数，**不会替换当前选定的参数**。要看定制效果用 `look`、`proof`，通过后执行第 7 节。`weather` 不会自动重做旧视频；复拍前将旧片与当时的 `weather.json` 一起另存。

|命令后缀|含义|应观察什么|
|---|---|---|
|`snow`|初雪，未配置时的默认值|贴近镜头的亮斑变大，远处雪点随慢动作降速。|
|`blizzard`|大雪，额外冻雾和更强横风|更多雪片，但近景仍有遮挡，不重算枝面积雪。|
|`rain`|冷调、雾化、快速下落的雨丝|雨丝不应变成贴屏直线；没有地面水花、湿材质和积水。|
|`fog`|按距离加深的林雾|近处爪子和远树应有不同对比度。|
|`wind`|阵风带动的金黄碎屑|碎屑的投影长度和明暗随时间改变，并非树木动力学。|
|`dawn` / `dusk`|晨曦 / 黄昏的光色与朝向太阳的雾光|影子仍来自原始渲染。若要移太阳，需修改场景并重拍。|
|`clear`|取消新增天气|保留原场景中的大气、落叶和尘埃。|

每次 `bash run.sh weather <名称>` 都从该预设重新开始，并以原子替换写入配置。所有预设接受 `--fog`（每米新增消光系数 0–0.25）；仅初雪、大雪、雨、风接受 `--wind`（横风 −6 至 6 米/场景秒）、`--density`（亮度倍率 0–4，不是粒子数）和 `--seed`（0–4294967295 的整数）。无效命令不覆盖旧配置。改回初雪：`bash run.sh weather snow`。

天气集成用例需要第 310 帧，若跳过则不算完整通过。测试检查有无遮挡时粒子贡献、相同种子复现、不同种子变化、预设差异和无效参数。`test_workflow` 在临时副本中检查资产缺失、无签名缓存、改场景后误复用、无效写入和并发锁。若工件目录只有部分 EXR 而缺少纹理，先恢复完整配套资产：Blender 即便最终跳过已渲染帧，启动时也会创建场景并读取贴图。

### 雪如何穿过镜头、却不穿进爪子

- `render.py` 写多层半精度 EXR。Combined 是线性图像，Mist 是线性距离除以 250 米，后期读回时乘 250。相机使用等立体角鱼眼，粒子不能套普通透视投影。
- `Flurry` 固定随机种子生成世界坐标和下落速度。按 `track["tau"]` 的慢动作时钟求每个快门时刻的位置，再用眼睛位置和旋转变到相机坐标。靠近树洞中心的粒子被剔除。
- 用物距、焦距参数和光圈算弥散圆，用快门两端的屏幕坐标形成短拖尾。前景深度更近时压低粒子贡献。Mist 边界会受运动模糊影响，要看爪尖、细枝和洞口的实际合成结果。慢镜头里的雨丝如果退化成雪点，用粒子真实速度投影一个有上限的短尾，不用屏幕固定角度画线；粒子环绕模拟盒边界时舍弃该快门样本组，免得画出跨屏拖线。
- 先对临近帧按深度和相机重投影降噪，再加光柱、尘埃与雪，随后处理失焦、眩光、眼睑、暗角、色差、AgX 和颗粒。把粒子放在时域降噪之后，避免雪被当成随机噪声抹掉。

## 7 · 正式渲染、断点续跑与异常恢复

```bash
caffeinate -i bash run.sh render
# 在另一个终端进入同一工作目录，只读查看：
bash run.sh status
```

`produce.py` 根据 `lid[:,1] < .999` 求必须渲染的帧集合。每批最多 50 张，渲染到临时文件后原子改名。`build/cycles.log` 保存详细记录。已存在的成片先备份：成功压制后会替换 `AmberLeap.mp4`。不要让两个控制器同时写入一个工程。

|现象|处理|
|---|---|
|第一帧长时间不出现|先检查 Metal 编译器和 Blender 进程。首次编译可能耗时数分钟，不把首帧直接乘以总帧数。用多批真实耗时 / 本轮新增帧数估算，并把后期时间另列。|
|Blender 5.2 的 `id properties not supported`|见 `src/bl.py`。每个集合独立创建节点组，直接绑定 `ci.inputs['Collection'].default_value = co`，不要再写旧版修改器自定义属性，也不要共享一个绑定了别的集合的组。|
|子进程退出 3|仅本项目的 `render.py` 用它表示还有下一批或发现异常黑块后撤回本批。控制器重数文件，连续两次没有进展就停止。不要把其他程序的 3 当成成功。|
|中断或断电|确认旧进程都退出。若未自动释放写锁，只移除空目录 `rmdir build/.busy`；再运行 `bash run.sh render`。脚本检查现有 EXR 的尺寸、通道和有限值；坏帧先手动移到备份目录再重跑。|
|资产不完整、签名不一致|恢复同一版本完整资产或新开目录。`assets.sh` 发现 `track.npz` 会跳过部分生成步骤，不能指望它修复任意缺失文件。不要删除签名假装兼容。|
|上次在后期或压制中断|复用已经通过检查的 EXR，重新生成全部后期 PNG 和视频；这里的断点恢复是渲染级而非编码级。|

## 8 · 验收和交付

```bash
bash run.sh qa
ffprobe -v error -show_entries stream=codec_name,width,height,avg_frame_rate,nb_frames,duration AmberLeap.mp4
ffmpeg -v error -xerror -i AmberLeap.mp4 -f null -
```

1. 核对 1920×1080、30/1、30 秒、900 帧，视频流为 H.264，无音轨；从头到尾解码无错误。全片验收需要保留相应的 `build/track.npz`。
2. 看 `build/qa.json` 的 `motion`、`luma` 与 `dark`。九段分别计算缩小后相邻帧绝对差的平均值；示例阈值为 0.4。非设计闭眼区低亮度异常应为空。变化值只能发现某些停帧和黑屏，不能证明动作合理。
3. 打开 `contact.jpg` 的 32 张抽帧，再播放实际短片，特别检查 9.6–12.8 秒落枝、17.3–21.3 秒捧果、鹰影和归巢。若某段明显穿模或抖动，修复后重验，不能只看退出码。
4. 交付可播放 MP4、分镜和许可；工程交换优先传源码和依赖，避免上传本地路径、日志、缓存和虚拟环境。

## 9 · 迁移到下一部短片

要对标原作画质而非只复现轻量样例，优先跑 [飞鸟 EXR 重制](REMASTER.md)：在新项目中共享资产生成，不共享松鼠 EXR 或相机轨迹。

想重建松鸦飞跃的双机位示例，请用 [飞鸟手册](BIRD.md)。飞鸟的局部坐标、时间轴、遮挡与接触测试和松鼠分开；`run.sh assets` 只用于共享森林资产。

- 雾量、季节、材质与运动分开改，每次对照相同帧号。需要取消雪时，执行 `bash run.sh weather clear`，再比较两版 `look`。这是只做后期即可复拍的例子。
- 改片长不仅是改 FFmpeg 的 `-t`。同时更新 `film.py` 和 `scene.py` 的时间轴、道具出现区间、`post.py` 的开合眼与曝光、控制器帧集、`audit.py` 的形状断言、抽帧和九段切点。换物种还要重做 `geo_paw.py`、`pawpose.py`、`rig.py` 及其接触逻辑。
- 使用助手时只让模型读取需要的函数和摘要，长任务交给本地控制器。只在样片、异常、验收时看图；不要逐帧把 900 张图或反复的完整日志塞进对话。
