---
name: blender-pov-film
description: Use when making Blender POV films. Render and verify.
version: 0.3.1
author: dliang001, Hermes Agent
license: MIT
platforms: [macos]
metadata:
  hermes:
    tags: [Blender, Cycles, POV, Animation, Metal]
---

# 第一视角程序化短片

## When to Use

适合需要可复现运镜、角色肢体接触、环境粒子和逐帧验收的 Blender 短片。附带可运行的松鸦双机位重制和《初雪藏秋》红松鼠示例。松鼠沿用 Zambrini 的 MIT 资产生成器和动作骨架。它不是通用文生视频模型；换物种需要重新设计骨骼、接触面及步态。示例只生成画面，无音轨。

## Prerequisites

Apple Silicon Mac、Metal、Blender 5.2.1、uv、FFmpeg/FFprobe，建议至少 25 GB 可用空间。用 `skill_view` 的 `skill_dir` 定位本目录。`scripts/` 是工程母版，**不要在已安装的 Skill 里渲染**。

## Procedure

1. 用 `read_file` 看 [镜头表](references/TREATMENT.md)，把主题写成带秒数、视线、接触点、运动和光线的分镜。改编时用 `search_files` 和 `read_file` 核对原作与衍生版的场景、镜头、快门、渲染通道及后期；列清哪些是复用的源码、资产、分镜或轨迹，哪些重新制作和渲染，是否用了现成视频。交付时沿用这个口径，不把源码改编说成直接采用原片，也不说成从零制作。确认素材授权，保留 LICENSE 和上游链接。
2. 用 `terminal` 把 `scripts/` 的 `src/`、顶层 `*.py`、`*.sh`、`requirements.txt`、许可和分镜复制到独立工作目录，按[中文操作手册](references/REBUILD.md)初始化并验证 Metal 与依赖。只有已核对签名、资产和帧覆盖的同场景 EXR 可复用；只改天气时另存母片和配置，不把已有成片当作工作副本覆盖。
3. 先定场景、灯光、视线和动作节拍，再执行 `bash run.sh assets`。要求沿用原流程换角色时，优先保留已验收的完整布景、镜头与线性 EXR 后期，只替换角色、接触、相机轨迹及与旧剧情绑定的效果；仅复用网格或同用 Cycles 不等于沿用流程。优先走 [飞鸟重制手册](references/REMASTER.md) 的 `produce_jay.py`：做 EXR、深度后期和双机位。仅需轻量调试时用 [v0.3 飞鸟技术样例](references/BIRD.md) 的 `bird-look`、`bird`、`bird-qa`，它直接输出 PNG。松鼠天气用 `bash run.sh weather <预设>`、`bash run.sh weather show`；不要把松鼠的时间轴、雪或洞内效果套给新角色。
4. 用正式镜头和后期试拍起步、最快运动、俯视、接触等关键帧；松鼠用 `bash run.sh look`，飞鸟技术样例用 `bash run.sh bird-look`。用 `vision_analyze` 对照参考：主观机位须读得出空间深浅、视线与落点，侧视须看清角色轮廓、关节和关键接触。修正穿模、大片失焦、玩具感或掩盖动作的枝叶，不能以加采样、加滤镜或测试全绿替代美术修正。天气与原版同帧比较；排查后期影响时，同一线性 EXR 仅做显示变换和走完整后期各出一张。不同场景和动作的版本不是模型 A/B，不以模型切换的时间相关性下因果结论，也不擅自换模型。
5. 正式渲染前看最有风险的一段**连续视频**，不要用静帧代替动作。松鼠用 `bash run.sh proof`；飞鸟用 `.venv/bin/python produce_jay.py Proof --range 0 43 --scale 50`，或另渲着枝短段；每侧预留至少 2 帧给后期重投影，不拿边界帧评估滤波。看闪烁、翼形、遮挡、收足和接触是否可读。只对照天气时用 `caffeinate -i bash run.sh compare`；六宫格不修改主片配置。
6. 在工程副本中用 `terminal(background=true, notify=true)` 启动 `caffeinate -i bash run.sh render`（松鼠）或 `caffeinate -i .venv/bin/python -u produce_jay.py Remaster --batch 42`（重制飞鸟）。每个帧缓存只运行一个写入控制器；若并行后期和渲染争抢资源，分开报告耗时，按最近批次重新估算。以 EXR、PNG、编码、验收的实测里程碑报告进度，不重复读取整段日志。
7. 松鼠运行 `qa`，旧飞鸟运行 `bird-qa`；重制控制器会验证两个独立母片，用 `jay_compare.py Remaster` 输出同步并排，并检查最终编码的关键画面。把技术验收（帧覆盖、完整解码、运动与接触测试）和视觉验收（对照基准后关键动作、光影和角色质感是否达标）分开报告；未达视觉门槛就标样片，说清哪段还差，不称同等品质成片。用 `MEDIA:` 加 MP4 绝对路径交付；对比明确左右、对齐动作时刻并保留独立母片。获授权发布时再核对 GitHub 提交、标签和发布页。

## Pitfalls

- 首帧可能长时间编译 Metal；先查编译进程与日志。不要把已缓存的样帧算进本轮吞吐量。
- EXR 和成品帧分开签名：场景、资产、姿态、相机、快门、渲染设置或 Blender 版本变更时新开 EXR 缓存；只改天气、调色和合成时保留已验证的 EXR，另建后期帧目录。按分辨率和模块身份隔离 Numba 缓存，避免代理常量或 `spawn` 的 `__mp_main__` 污染母版。不要删除签名硬续跑或复用来源不明的缓存。
- `run.sh` 的 `.busy` 目录是写锁，不能在有进程写入时移除。故障处理见手册。
- 用 `search_files` 先定位函数再读少量代码。硬件渲染不消耗模型 Token，反复重读长文档、源码和完整日志会消耗。
- 雨雪和风中碎屑按深度合成，晨曦/黄昏改变空气透光与颜色，不重算太阳位置、湿表面或树枝形变。不要把[路线图](references/ROADMAP.md)的目标当作已支持的功能。

## Verification

执行 `.venv/bin/python -m unittest -v test_weather test_workflow test_bird`；若只有初始化而没有 310 帧，集成用例会跳过，应先 `look` 再测。临时测试副本必须链接完整 `.venv`，单独链接 `python` 可能丢失 `pyvenv.cfg` 和 NumPy。目视六个样帧和连续动作；按眼睑掩码验 EXR，再按完整时间轴验 PNG。松鼠样例必须为 30 秒、1920×1080、30 fps、900 帧，九段都有变化，能完整解码，`dark` 为空。检测到异常黑块、穿模或大片模糊时回到相关阶段，修复前不宣称完成。飞鸟重制须两路各 6 秒、1080p、30 fps、180 帧，运行 `test_jay_flight` 和 `test_jay_picture`（给出两路 EXR）。旧飞鸟基线为每路 720p、24 fps、144 帧。改时长或帧率时同步修改所有轨迹、切点及验收断言。
