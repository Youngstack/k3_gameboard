# 电报解码台 · K3 独立实验

验证三位短码、三种尺寸的显示更新和两种字幕显影，不修改正式剧情、存档、按键协议或首版验收看板。固定测试码 **B9A** 已写在屏幕上，不是解谜内容。灰阶风景是程序生成的测试图；页面使用英文标签，不拿它验证中文排版。

## 主机

Linux，先安装仓库的 `requirements-m1.txt`。运行：

```sh
make telegraph-host
make test-telegraph
```

`telegraph-host` 用与 K3 相同的 C 状态机回放成功路径。测试以内存/临时目录及假 FBInk 捕获真实绘图请求，校验三种补丁叠加与整页像素一致、直接/分步显影、错误码、退格取消、重复提交、坏图，以及局刷失败或超时后的整页回退。主机输出的 `update=` 表示绘图命令已返回，不是屏幕稳定时刻。

| 操作 | 主机动作 | 使用已验证的 M1 映射 |
| --- | --- | --- |
| 候选字符前进 / 后退 | `A` / `B` | SELECT_A / SELECT_B（1 / 2） |
| 候选字符填入光标 | `NEXT` | NEXT（4） |
| 删最后一位 | `PREV` | PREV（5） |
| 校验三位短码 | `OK` | CONFIRM（3） |
| 按当前状态整页重绘 | `FULL` | ARCHIVE（6） |
| 清空并返回初始页 | `BACK` | BACK（7） |
| 退出实验 | `EXIT` | EXIT（8） |

每位从 A 开始，A–Z、0–9 循环。A → NEXT 填 B，B → NEXT 填 9，再按 NEXT 填 A，最后 OK。正确后相框单独更新；A 按两次对比「浅灰 → 正常深度」，B 一次直接揭示。这里验证的是**用已验证的实体键挑字符**，不是直接映射 K3 QWERTY 或输入法。

## Kindle 实机（尚未执行）

1. 先完成 M1 的 G01 启动/恢复和 G03 按键无冲突核对。使用已验证的同一事件节点与完整键表；不要照抄他人的 Linux 键码。原厂界面抢键就停，不启用抓键或修改原厂框架。
2. 在 Linux 配好 [K3 工具链](../../toolchain/README.md)，运行 `make telegraph-k3`。其 `dist/telegraph/` 是**独立**目录，含实验二进制 `page-demo`、图、启动及停止脚本；不含 FBInk。传输到自己的新目录（如 `/mnt/us/dianxi-telegraph-test/`），不要覆盖 M1 或 Cinema 365 文件。若使用打包附件，先在主机解包运行 `sha256sum -c SHA256SUMS`。核对二进制可执行。
3. 从已授权的 Kindle shell 执行，替换成实测绝对路径。以下 `eventN`、键表路径是占位：

```sh
T=/mnt/us/dianxi-telegraph-test
F=/mnt/us/cinema365-test/fbink   # 仅在此路径上已有经验证的 K3 FBInk 时使用
E=/dev/input/eventN
M=/mnt/us/你的已验证键表.txt
sh "$T/launch-test.sh" --event "$E" --map "$M" --fbink "$F" --seconds 120 --verified-no-conflict
```

4. 按上表输入，逐次看单行（540×84）、相框（540×292）、字幕（540×70）；用 ARCHIVE 看相同状态的整页重绘。用 BACK 重来，对照 A 两步和 B 一步。每次等画面可读后再继续，不要把快连按当成要求。刷图期间队列会丢弃，并等待相关实体键松开，防止串页。
5. 用手机录像分别记录从**实体按下到画面稳定**的耗时、周边边框是否被牵连、同区域反复刷新后是否残留可读旧字。每种更新做 10 次，分别报告中位数、最慢一次和残影；这不是 G03 的 20 次 P95 验收。灰阶过渡若不自然则不用。如果局刷调用报错，程序在本次会话退回整页；如果调用成功但肉眼看到残影，可临时以 `DIANXI_LAB_FULL=1 sh "$T/launch-test.sh" ...` 做纯整页对照。
6. 用退出动作，或另一个已授权 shell 运行 `sh "$T/stop.sh"`，然后按原厂 Home 核对阅读界面和按键时限恢复。应用不强制重启原厂界面、不改系统分区、RTC、时钟或开机项。限时守护负责停止实验，不承诺恢复正在刷新的画面。

K3 端沿用同一受限 FBInk 子进程。局部路径提交裁切过的 PGM 和图像偏移，不请求全局黑闪；全屏路径请求整页刷新，但旧 `einkfb` 未必黑闪。[FBInk v1.25.0 区域路径](https://github.com/NiLuJe/FBInk/blob/v1.25.0/fbink.c#L1625-L1663)
