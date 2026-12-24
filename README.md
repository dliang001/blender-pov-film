# Blender POV Film · 第一视角程序化短片

把「一只松鼠在初雪里带回一枚橡果」拆成可以重拍的眼睛轨迹、爪子动作、森林和光。仓库包含一个 **Hermes Skill** 和一套可独立运行的 **Python + Blender Cycles** 工程。可以只看教程，也可以直接渲染。

![《初雪藏秋》成片截图：树洞、树枝奔跑、跳跃、林地、捧起橡果、鹰影](docs/preview.jpg)

《初雪藏秋》是对 [Zambrini / Squirrel View](https://github.com/Zambrini/squirrel-view-opus-5-6/tree/58a137cf65fce8c2e81041c948b04234eba3e2e8) 的 **MIT 改编**，不是从零发明的动画引擎。保留森林生成、红松鼠肢体和动作骨架，改写秋叶、光照、跃起时的视线和翻滚，加入随场景时间减速、受深度遮挡的雪，并适配 Blender 5.2。这里不含音轨、视频模型或下载素材的步骤。

**[完整中文教程](skills/blender-pov-film/references/REBUILD.md) · [九段分镜](skills/blender-pov-film/references/TREATMENT.md) · [Skill 指令](skills/blender-pov-film/SKILL.md) · [运行入口](skills/blender-pov-film/scripts/run.sh)**

## v0.3.1 · 《林间飞羽》Cycles 重制

![同时间的旧版主观、重制主观与重制侧视](docs/remaster.jpg)

恢复原作的分层林景、物理天空、等立体角鱼眼和亚帧运动模糊。重做松鸦轮廓、覆羽和翼尖弯折；同一条飞行轨迹从两个机位重新渲染为线性 EXR，再做深度后期。**不复用原作视频或 EXR**。新版两路各 6 秒、1920×1080、30 fps、180 帧，无声；旧技术样例仍可运行。

在独立目录运行过 `init` 和 `assets` 后：

```bash
caffeinate -i .venv/bin/python -u produce_jay.py Proof --scale 50 --range 0 43
# 检查连续样片后，再渲染全片并做双机位对照：
caffeinate -i .venv/bin/python -u produce_jay.py Remaster --batch 42
.venv/bin/python jay_compare.py Remaster
```

[重制手册、同 EXR 后期对照与模型 A/B 方法](skills/blender-pov-film/references/REMASTER.md)。

## v0.3 · 飞鸟技术样例与大雪

松鸦飞行示例：从树枝蹬离，收足振翅、滑翔、制动伸爪、抓枝。用一条动作轨道拍成两段 6 秒短片：第一视角与检视足趾和翅膀的侧视镜头。两路都是 1280×720 / 24 fps。鸟和松鼠是不同角色及运镜，不是同一模型换皮。

![《林间飞羽》主观镜头与侧视](docs/bird.jpg)

```bash
# 已在独立工作目录执行 init 和 assets 后
caffeinate -i bash run.sh bird-look
caffeinate -i bash run.sh bird
bash run.sh bird-qa
```

松鼠的 `bash run.sh weather blizzard` 新增大雪预设：更密的横风雪花和雾化远景，仍复用原 Cycles EXR，暂不模拟积雪覆盖。详见[飞鸟与大雪的中文操作手册](skills/blender-pov-film/references/BIRD.md)。

![松鼠版：同一飞跃帧的初雪与大雪](docs/blizzard.jpg)

## v0.2 · 同一次飞跃，六种天气与光色

![第 310 帧：初雪、阵雨、林雾、风起、晨曦、黄昏](docs/weather.jpg)

同一套 Cycles 画面和深度，分别合成雪、雨、雾、风中碎屑、晨曦和黄昏。可切到 `clear` 关闭新增效果。这里的风不是树木动力学，晨昏不是重新计算太阳和投影。后续版本详见 [到 v1.0 的路线图和验收标准](skills/blender-pov-film/references/ROADMAP.md)。

## 先看结果，再决定是否跑全片

- 已验证环境：Apple Silicon Mac、Blender 5.2.1、Metal、uv 管理的 Python 3.12、FFmpeg / FFprobe。脚本包含 macOS 专用命令，未适配 CUDA、Windows 或纯 CPU。
- 成片：H.264，1920×1080，30 fps，30 秒，900 帧，无声。示例的 19 帧闭眼由后期生成，剩余 881 帧由 Cycles 渲染。
- 一次 M5 Pro 实测：已有 6 张样帧后，余下 Cycles 批次用时约 59 分钟，不含资产生成、首次着色器编译、后期和压制。工作文件约 13 GB，建议预留至少 25 GB。机器、版本和镜头不同，时间会变。

## 快速运行（不要求安装 Hermes）

先备好 Git、uv、Blender、FFmpeg，确保命令行可用。从一个新的父目录执行。每个版本使用单独工作目录，避免把渲染文件写入 Skill。

```bash
git clone https://github.com/dliang001/blender-pov-film.git
cd blender-pov-film
S="$PWD/skills/blender-pov-film"
WORK="$HOME/Movies/AmberLeap-demo"
mkdir -p "$HOME/Movies"
mkdir "$WORK" && cp -R "$S/scripts/src" "$S/scripts/"*.py "$S/scripts/"*.sh "$S/scripts/requirements.txt" "$S/LICENSE" "$S/references/TREATMENT.md" "$WORK/" && cd "$WORK"
```

若目录已存在，请换一个新名字，或进入已有工作目录后从上次中断处继续。下面各步成功后再进行下一步。

```bash
bash run.sh init                # 只检查设备及安装隔离依赖
caffeinate -i bash run.sh assets # 生成纹理、网格、动作、光照贴图
bash run.sh weather rain         # 可选；不选择时默认初雪，换回用 weather snow
caffeinate -i bash run.sh look   # 六张实际样帧 → build/look.jpg
caffeinate -i bash run.sh proof  # 2.7 秒连续片头 → build/proof.mp4
```

想比较六种预设，在 `assets` 成功后运行 `caffeinate -i bash run.sh compare`。这会补齐飞跃段需要的 EXR，输出 `build/weather.jpg` 和 `build/weather.mp4`（3 秒、90 帧），不改变主片选择。具体参数与测试见[天气操作说明](skills/blender-pov-film/references/REBUILD.md#weather)。

检查样帧和片头之后再启动长任务。**渲染或重做会替换工作目录的输出，已有满意版本先另存。**

```bash
caffeinate -i bash run.sh render # 自动续渲、后期、编码和检查
bash run.sh qa                   # 只复核已有成片，不重新渲染
```

输出为 `AmberLeap.mp4`、`contact.jpg` 和 `build/qa.json`。另开终端进入同一工作目录可用 `bash run.sh status` 查看进度。请勿同时启动多个写入任务。

## 安装为 Hermes Skill（可选）

在仓库根目录执行以下命令。保留仓库，符号链接指向其中的 Skill。先检查代码；仓库更新也会同步到链接。

```bash
DEST="${HERMES_HOME:-$HOME/.hermes}/skills/media"
mkdir -p "$DEST"
ln -sh "$PWD/skills/blender-pov-film" "$DEST/blender-pov-film"
```

新会话中可让助手加载 `blender-pov-film`。示例：

> 用 blender-pov-film 做一版深秋第一视角短片。保留松鼠的攀爬与捧果动作，改成晨雾。先给我六张样帧和连续片头，等我确认再跑全片。

这个模板会生成松鼠示例，**不会自动把一句提示变成任意动物或场景**。换物种涉及新的步态、肢体绑定和碰撞测试。教程标出了哪些修改能直接复用 EXR，哪些必须重拍。

## 署名与许可

保留上游 [MIT 许可](LICENSE) 和版权声明。分发修改版时请保留许可与来源。仓库只包含工作流、源码、依赖清单和成片抽帧，不存放完整 MP4、EXR、虚拟环境或个人会话数据。
