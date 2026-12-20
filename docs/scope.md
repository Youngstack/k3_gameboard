# M1 的范围与接口（G00）

M1 包含同一通来电的三个逻辑页面：来电、档案一、档案二。来电的 A/B 高亮和确认反馈是同页变体，一次会话最多确认一次。四条三日路线、双槽存档和上海自然日字段是后续合同，M1 不提供日期、存档、RTC 或完整剧情运行时。电影播放器及 Zif 保持独立。

- `contracts/action-v1.json` 定义动作 1–9 和事件边缘 1–3。物理键码另行实测，不把未测代码写成设备事实。选项只高亮，确认无选中项无效；查档保留来电状态；重复和唤醒不提交。
- 规则核心统一接口见 `src/core/m1.h`：`m1_init(struct m1 *)`、`m1_event(struct m1 *, unsigned action, unsigned edge, unsigned key)`、`m1_page(const struct m1 *)`、`m1_commits(const struct m1 *)`。控制器串行处理事件；0 表示无变化，1 表示请求刷新，2 表示退出。CLI 返回 0 正常退出，1 I/O 故障，2 配置或参数问题，124 到时，130 信号退出。具体外部启动器状态见设备文档。
- 每页为固定头 `P5\n600 800\n255\n` 和 480000 字节 8-bit 像素，灰值为 0–255 间隔 17；设备 framebuffer 的 4 bpp 与文件 L8 分开记录。测试包 `manifest.json` 为 M1 部署专用，不冒充未来的通用故事清单。
- `contracts/examples/` 最小正例只验证数据格式（零摘要是结构示例，不是有效文件校验和）；`tests/contracts/` 检查缺字段、字段类型、路径越界、未知动作和图引用以及重复 ID。故事工具和真实文件摘要验证留待 G04；存档语义与故障注入留待 G06。
- 原接收方、回信、选择结局与凭证不修改；路线逐步预期在 `tests/fixtures/routes.json`，时间样例在 `tests/fixtures/clock.json`。查看原型不执行三日路线。
