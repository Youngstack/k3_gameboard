# 滇西来信 · Dianxi K3

为 Kindle Keyboard 3 设计的离线中文互动小说。第一篇以滇西通信站为虚构场景，三天内两次选择产生四种凭证、两种结局。制作端预渲染中文页面，K3 通过实体键交互，独立维护状态。Zif 作为独立的经典游戏解释器保留。

**当前状态**　M1 工程样机（G00–G03）。主机与交叉编译见 [本轮报告](reports/m1-20261220/M1.md)。真机尚未验收；这不是 v0.1 发布版。

## 制作端（不需要 Kindle）

需要 Python 3.12、C99 编译器、GNU Make。制作中文样张还需 Noto Sans CJK SC Regular v2.004，具体许可、指纹和选取方式见 [字体说明](assets/fonts/NOTICE.md)。制作端离线可继续运行，首次准备依赖时要先下载。

```sh
make check
python3 -m venv .venv
. .venv/bin/activate
python3 -m pip install -r requirements-m1.txt
make test-m1
python3 tools/host_preview.py
```

打开 `http://127.0.0.1:8765/` 试玩。网页每次通过同一 C99 主机程序回放，规则不在浏览器重复实现。也可查看 `dist/proofs/preview.html`，或用终端回放 `dist/host/page-demo --pages dist/proofs --script tests/fixtures/m1-demo.txt`。手工指定字体：`make proofs FONT=/path/to/NotoSansCJKsc-Regular.otf`。选择高亮、确认反馈、查档两页和退出都在 M1；正式存档、自然日互动和完整故事尚未实现。

## ARMv6 构建（不接触设备）

安装 [指定 K3 工具链](toolchain/README.md)，将工具链的 `bin` 加到 PATH，再运行：

```sh
make k3-probe page-demo
make package-m1
```

测试包为 `dist/m1/dianxi-k3-m1.zip`，包含独立测试程序、样张、校验和及恢复手册，但不捆绑 FBInk，也不预设实机键码。交叉编译成功不代表 Kindle 的内核 ABI、事件节点及屏幕功能已经通过。先按 [真机恢复手册](docs/k3-recovery.md) 与 [独立测试清单](docs/M1-TEST.md) 走只读探测，再上屏，再验按键和退出。不要改系统时间、根分区、原厂框架或 RTC。

## 独立 K3 实验

[电报解码台：三位短码、局部刷新与两步显影](experiments/k3-telegraph/README.md)。只用于技术对照，不改变正式剧情或现有验收结论。

## 资料

| 入口 | 用途 |
|---|---|
| [完整开发计划](docs/Dianxi-K3-Plan.md) | 规划快照、工程路径、依赖、阈值与回退 |
| [验收看板](docs/Dianxi-K3-Checks.html) | 下载原始 HTML 到本地浏览器打开，34 项必测和 2 项可选实验。导出 JSON 留档，仓库中的 HTML 是空白模板 |
| [四条预期路线](tests/fixtures/routes.json) | 由设计表独立整理，供后续引擎回放使用 |
| [验收索引](docs/acceptance.json) | 与看板共用的检查项，便于按编号定位归档证据 |
| [硬件基线](https://github.com/Youngstack/cinema365/tree/9308ac01705a652308914750c77785088c1b9f46/kindle) | 同一台 K3 的既有实验。游戏竖屏 600×800，勿复用电影横屏画布 |

字体文件和 FBInk 二进制不纳入源码；中文预渲染图片由合规的字体生成。不要把个人密钥、原始设备日志和未确认可分发的字库放进仓库。
