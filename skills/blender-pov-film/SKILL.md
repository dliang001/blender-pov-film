---
name: blender-pov-film
description: Use when making Blender POV films. Render and verify.
version: 0.3.0
author: Hermes
license: MIT
platforms: [macos]
metadata:
  hermes:
    tags: [Blender, Cycles, POV, Animation, Metal]
---

# 第一视角程序化短片

## When to Use

适合需要可复现运镜、角色肢体接触、环境粒子和逐帧验收的 Blender 短片。附带可运行的松鸦飞跃和《初雪藏秋》红松鼠示例。松鼠沿用 Zambrini 的 MIT 资产生成器和动作骨架。它不是通用文生视频模型；换物种需要重新设计骨骼、接触面及步态。示例只生成画面，无音轨。

## Prerequisites

Apple Silicon Mac、Metal、Blender 5.2.1、uv、FFmpeg/FFprobe，建议至少 25 GB 可用空间。用 `skill_view` 的 `skill_dir` 定位本目录。`scripts/` 是工程母版，**不要在已安装的 Skill 里渲染**。

## Procedure

1. 用 `read_file` 看 [镜头表](references/TREATMENT.md)。先把用户的主题写成带秒数、视线、接触点、运动和光线的分镜；若是新片，先明确哪些模型、路径和效果能复用。确认素材授权，保留 LICENSE 和上游链接。
2. 用 `terminal` 在新工作目录复制 `scripts/` 下的 `src/`、顶层 `*.py`、`*.sh`、`requirements.txt`，另存 LICENSE 和分镜；禁止复制旧 build。按照 [中文操作手册](references/REBUILD.md) 初始化环境，确认有 Metal 设备且依赖可导入。
3. 先修改配色、灯光、眼睛方向和动作节拍，再执行 `bash run.sh assets`。松鼠大雪用 `bash run.sh weather blizzard`。飞鸟从 [双机位流程](references/BIRD.md) 运行 `bird-look`、`bird`、`bird-qa`，不要用松鼠的时间轴或天气后期替代。检查轨迹有限、巢穴落点可见、EXR 必需帧数合理。按需求用 `bash run.sh weather rain` 选择预设，用 `bash run.sh weather show` 记录参数，默认 `snow`。
4. 执行 `bash run.sh look`，用 `vision_analyze` 查看 `build/look.jpg` 和关键原图。检查主体与焦点、毛发、爪与果壳接触、洞口逆光、粒子遮挡。看不清时先改母版的工作副本，不要以脚本退出码替代画质验收。
5. 执行 `bash run.sh proof`，提交 `build/proof.mp4` 供预览，明确它是片头而非全片。检查连续帧眨眼、重影、闪烁；对有风险的其他动作另做连续区间测试。不要用静帧平移代替动作。需要对照天气时，运行 `caffeinate -i bash run.sh compare` 生成 `build/weather.mp4`，查看飞跃片段的六宫格。这只比较内置预设，不读取自定义参数来替换其中一格，不代表主片已经完成。
6. 正式出片用 `terminal(command="caffeinate -i bash run.sh render", background=true, notify=true)`，工作目录为工程副本。只运行一个控制器。长任务按里程碑报告 `bash run.sh status` 的实际计数，不反复把整段日志送回模型。
7. 进程完成后复核 `bash run.sh qa`、`build/qa.json`、`contact.jpg` 和主片。交付时在聊天中用 `MEDIA:` 加 MP4 的真实绝对路径；附上分辨率、时长、声音状态和已知问题。

## Pitfalls

- 首帧可能长时间编译 Metal；先查编译进程与日志。不要把已缓存的样帧算进本轮吞吐量。
- 同一场景可断点续渲；只改 `weather.json`、`src/weather.py` 或 `src/post.py` 可复用 EXR。预览使用隔离的 Numba 缓存，不能用半分辨率覆盖母版帧。场景签名不同要开新工作目录，不能删签名强行续跑。已有成片先另存，再进行重做。
- `run.sh` 的 `.busy` 目录是写锁，不能在有进程写入时移除。故障处理见手册。
- 用 `search_files` 先定位函数再读少量代码。硬件渲染不消耗模型 Token，反复重读长文档、源码和完整日志会消耗。
- 雨雪和风中碎屑按深度合成，晨曦/黄昏改变空气透光与颜色，不重算太阳位置、湿表面或树枝形变。不要把[路线图](references/ROADMAP.md)的目标当作已支持的功能。

## Verification

执行 `.venv/bin/python -m unittest -v test_weather test_workflow test_bird`；若只有初始化而没有 310 帧，集成用例会跳过，应先 `look` 再测。临时测试副本必须链接完整 `.venv`，单独链接 `python` 可能丢失 `pyvenv.cfg` 和 NumPy。目视六个样帧和连续动作；按眼睑掩码验 EXR，再按完整时间轴验 PNG。松鼠样例必须为 30 秒、1920×1080、30 fps、900 帧，九段都有变化，能完整解码，`dark` 为空。检测到异常黑块、穿模或大片模糊时回到相关阶段，修复前不宣称完成。飞鸟样例须两路各 6 秒、720p、24 fps、144 帧及连续接触检查。改时长或帧率时同步修改所有轨迹、切点及验收断言。