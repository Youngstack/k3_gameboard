# 电报解码台实验复验 · 2026-12-20

基线 `4b1c766`。本次是 G03 的独立技术对照，不改动该阶段的硬件判定，也不是正式发布。

| 层次 | 结果 | 命令与实测 |
| --- | --- | --- |
| 主机 | PASS | `make check test-m1`；原有 42 组黑盒回放、30/30 有效确认、主机预览、原厂输入/显示适配假件及守护回归通过 |
| 主机 | PASS | `make telegraph-host test-telegraph`；成功路径回放，5 组新增集成用例通过；裁切合成像素与整页一致，三档区域数据均为 16 级灰阶 |
| 交叉编译 | PASS | `make telegraph-k3`，KOReader koxtoolchain 2026.08 kindle 归档校验通过，GCC 14.4.0。ELF32 ARMv6/EABI5 静态软浮点、Linux ABI 2.6.22，无动态装载器或共享库；见 [编译输出](build-info.txt) |
| Kindle 实机 | NOT TESTED | 短码按键、局刷范围、实际耗时、灰阶与残影、原厂界面恢复均待设备测试 |

具体上机对照见 [电报解码台说明](../../experiments/k3-telegraph/README.md)。
