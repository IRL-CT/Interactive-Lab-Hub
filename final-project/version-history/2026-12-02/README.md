# 2026-12-02 v1-v4 历史记录

本目录把当天四个原始 ZIP 的源代码按版本顺序恢复成四个独立 Git 提交。归档提交是在本次整理时创建的，日期指原始版本的生成日期，不代表原始开发时已经存在这些提交。

| 版本 | 主要变化 | 提交 |
| --- | --- | --- |
| v1 | 首个实时第二关：双 Pi 传感器输入、共享游戏状态、摇杆/颜色校准、协作地图移动。 | [6782fa3](https://github.com/SinaL0123/Interactive-Lab-Hub/commit/6782fa3c406e988e16e9df84e21e3f5f03f749ef) |
| v2 | 缩短采样等待，增加个人校准重置、摇杆原始值显示、旋转安装的轴识别及操作反馈。 | [3e3fd13](https://github.com/SinaL0123/Interactive-Lab-Hub/commit/3e3fd13b507d339b39b388e31f640138c3ea34af) |
| v3 | 引导式自动采样，拆分校准、游戏和成功页面；以服务端确认结果更新校准进度。 | [fa703f4](https://github.com/SinaL0123/Interactive-Lab-Hub/commit/fa703f4fa0895069167c31dc1b90896a3290b30d) |
| v4 | 颜色任务改为两轮；游戏中重新校准时保留位置和进度，支持恢复/取消，以及明确标注的个人手动颜色确认。 | [a961c26](https://github.com/SinaL0123/Interactive-Lab-Hub/commit/a961c26c9969b8616a6cd42fcdad9a8685bcc776) |

## 查看和取回

- 当前 `source/` 是 v4 的完整原始源码。点击表格内任意提交，再使用 Browse files，即可查看该版本的 `final-project/version-history/2026-12-02/source/`。
- 比较相邻提交可以查看版本差异。需要恢复时，从对应提交的历史目录取回源码到单独目录，再按其 LIVE_SETUP.md 操作。
- `manifests/v1.json` 至 `v4.json` 记录各原始 ZIP 的文件名、SHA-256，以及解压后每个文件的 SHA-256。
- 归档目录不包含运行时校准数据或录音。原始 ZIP 未包含的文件没有被补写进原始快照。

## 当前部署代码

当前运行代码仍位于 [escape-together](../../escape-together/)，包含在 v4 后加入的自动启动、Git 自动更新和传感器服务。这次整理仅增加历史目录与进度文档，没有用旧版覆盖运行代码。

四个 ZIP 的实时实现主要针对第二关。快照中存在其他关卡的界面和模拟逻辑，不代表三个关卡已完成真实硬件联调，也不代表双 Pi 对讲已实现。

## 本次校验

- 四个版本所有 Python 源码均通过语法检查。
- 各版本运行 `python3 -m unittest discover -s tests -p 'live*.py' -v`。
- 各版本运行全部 `tests/*.test.cjs`；存在 `tests/live-ui.cjs` 的版本也运行该检查。
- v1/v2/v3/v4 分别运行 10/11/12/12 组命令，全部通过。网络测试使用本机模拟传感器和 HTTP/WebSocket。
- 以上不替代两台真实 Pi、真实浏览器和三个关卡的完整试玩。

当天硬件实测与后续任务见 [进度记录](../../docs/2026-12-02-status.md)。
