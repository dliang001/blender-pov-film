# 《林间飞羽》：沿原作渲染流程重拍

本例复用 [Zambrini 的 Squirrel View](https://github.com/Zambrini/squirrel-view-opus-5-6/tree/58a137cf65fce8c2e81041c948b04234eba3e2e8) 的 MIT 森林场景、材质、等立体角投影与光学后期；重建松鸦的身体和羽层、动作的相机轨迹及其逐帧后期。没有用原作的 MP4、线性帧、松鼠动作轨迹或音轨。旧飞鸟 PNG 管线保留为 [v0.3 技术样例](BIRD.md)。

## 从公开源码重跑

按[工作目录准备](REBUILD.md)复制 `scripts/src`、顶层的 Python、Shell、依赖清单和 MIT 许可到一个新的工作目录。Apple Silicon Mac + Blender 5.2.1/Metal + Python 3.12/FFmpeg 是已验证组合。下面命令都在工作副本执行，不在已安装 Skill 内生成帧。

```bash
bash run.sh init
caffeinate -i bash run.sh assets
.venv/bin/python -m unittest -v test_jay_flight test_jay_picture
```

`assets` 是独立资产生成入口，会顺带建立松鼠轨迹与太阳贴图；飞鸟只用其中的 `build/geo`、`build/tex` 和 `build/agx.npz`。没有两路测试 EXR 时会跳过两项图像集成检查，不能算全过。不要复制其他场景的 `build/exr`。

### 1. 连续短段 → 双机位审看

```bash
caffeinate -i .venv/bin/python -u produce_jay.py Proof --scale 50 --spp 10 --range 0 43
.venv/bin/python jay_compare.py Proof
```

`--range` 为从零开始的包含端点帧区间。重点看片头对脚下枝面的一瞥和蹬离。要看制动到抓枝，可用新工作名和 `--range 124 164`。留足邻帧，查看连续画面中翼缘拖影、足趾是否滑移，和侧机位是否被近处树叶遮挡。低分辨率只能筛问题，至少在正式分辨率跑陡俯视和落枝代表段，再判断暗块、羽缘和实际落点。

### 2. 真正的两路成片

```bash
caffeinate -i .venv/bin/python -u produce_jay.py Remaster --scale 100 --spp 14 --batch 42
NUMBA_CACHE_DIR="$PWD/build/numba" .venv/bin/python -m unittest -v test_jay_flight test_jay_picture
.venv/bin/python jay_compare.py Remaster
# 可选：对照同一时间线的旧版第一视角。左旧，右新。
.venv/bin/python jay_compare.py Remaster --old ForestJay-POV.mp4
```

- 主观与侧视分别输出 `ForestJay-Remaster-pov.mp4`、`ForestJay-Remaster-side.mp4`，各 6 秒、1920×1080、30 fps、180 帧、无声。并排视频是审看用的 `ForestJay-Remaster-dual.mp4`。比较脚本检查时长与输出帧数；若输入旧片，起点一致由使用者确认。
- `build/Remaster/exr/{pov,side}` 保存物理景深、居中快门的线性 Combined 与 Mist；深度像素值乘 250 m。`camera/` 在 `exr/` 下保存每帧眼位、旋转与焦点。`picture-*` 是分开的后期输出；`qa.json` 记录该次范围与技术验收。重跑同参数会按帧补齐，原子替换 EXR/PNG 和编码结果。相机、场景、渲染档或资产修改后用新工作名；同一工作名只允许一个写入进程，别在活动渲染时移除 `busy`。只改后期脚本时用已有线性缓存，后期输出另分目录。改变输出区间时另起工作名，以免覆盖上一次的 MP4。
- 图像单测默认读 `build/Remaster/exr` 的帧 16，也可置 `JAY_TEST_EXR`、`JAY_TEST_FRAME` 指向正式尺度的双路样段。帧数、解码、投影往返、光照和趾节代理检查只是技术门槛；还要打开最终双机位，抽看起飞、最快振翅、制动和着枝。此示例仍有少数侧视时刻被枝叶遮挡，落点有真实快门模糊；没有任意避障模拟。

### 3. 找出改进到底来自哪里

先固定同一线性 EXR，只改后期。下面两路 PNG 都走相同曝光的 AgX，唯一区别是是否加整套光学后期。稀疏样帧无法验证时域改善；评估重投影要有连续邻帧。

```bash
export NUMBA_CACHE_DIR="$PWD/build/numba" NUMBA_NUM_THREADS=2 OPENBLAS_NUM_THREADS=1
.venv/bin/python src/jay_grade.py build/Remaster/exr build/Before pov --frames 16,63,139 --raw
.venv/bin/python src/jay_grade.py build/Remaster/exr build/After pov --frames 16,63,139
```

重制的主要视觉差异在做后期**之前**就能看到：原作的林冠、近枝遮挡、地面散布与远林恢复了视差；主观镜头先看足下再对落点，鱼眼和快门让近景掠过有速度；侧视的连续轮廓、覆羽和腕翼屈伸减少了拼块感。辉光、颗粒和色调负责收尾。正视黑斑时对照 Combined 黑像素与 Mist：如果黑块距眼睛仅几厘米并跟随俯仰，先查喙、胸和羽片。只从主观机位的相机射线隐藏有问题的网格，保留阴影、世界及侧机位外形，然后重渲同帧复查，而非宽松阈值。

**不同模型如何对比？** 模型会影响它写出的脚本、方案和取舍，不是 Cycles 的渲染变量。用同一模型修复管线后画质仍能改善，意味着换模型不是这次改善的必要条件，不意味着模型差异为零。要评估两个模型，给相同的源码、场景和动作 brief，从同一提交分别开工作副本；固定一段相同秒数、分辨率、采样和迭代预算，盲看机位可读性、羽翼、接触、穿模与首次通过率。至少比较几个短段；不要用题材、资产、时间预算都不同的两支片排名。仅想评估后期，优先用上面的同 EXR 对照，而不是重生成整片。
