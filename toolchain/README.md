# K3 交叉工具链

本项目使用 KOReader [koxtoolchain 2026.08](https://github.com/koreader/koxtoolchain/releases/tag/2026.08) 的 **kindle** 目标（对应 K2/DX/DXG/K3，非 kindlek5、kindlepw2），Linux x86_64 宿主。构建报告记录真实工具链及 ELF，不用宿主二进制代替。macOS 使用 Linux x86_64 环境运行相同命令，不能把未经验证的通用发行版 ARM 编译器视为等价。

在构建机准备下载目录，不在 Kindle 上运行如下命令：

```sh
curl -fL --output kindle.tar.zst https://github.com/koreader/koxtoolchain/releases/download/2026.08/kindle.tar.zst
printf '%s\n' '4aa5751f5e29268d91999d4754d14ce0d6db5510e46b26bd7b2a8ce25fe09ad8  kindle.tar.zst' | sha256sum -c -
mkdir -p "$HOME/dianxi-toolchain"
tar --zstd -xf kindle.tar.zst -C "$HOME/dianxi-toolchain"
export PATH="$HOME/dianxi-toolchain/x-tools/arm-kindle-linux-gnueabi/bin:$PATH"
```

从项目根运行 `make k3-probe` 和 `make page-demo`。也可显式设置单个 **编译器路径** `K3_CC=/abs/path/arm-kindle-linux-gnueabi-gcc`；`K3_READELF` 默认使用主机 GNU readelf。工具链与解包目录不作为游戏包内容分发。若通过校验但工具链不同，要重新做硬件验收。

构建后以同名的 `.build-info.txt` 核对：ELF32、ARMv6、EABI5/soft-float、静态（无 PT_INTERP、无 DT_NEEDED）、GNU ABI tag 上限 Linux 2.6.26。已验证官方工具链的标记下限为 2.6.22。该元数据只是交叉构建证据，不能证明 K3 的设备驱动和运行行为，也未用模拟执行代替设备测试。

构建使用该工具链自带 GNU C Library 2.9（静态）及 GCC 运行时。工具链版本链接提供配置和构建来源；归档的 `share/licenses/glibc/COPYING.LIB` 等是对应许可原文。项目的 C 源和完整编译、链接命令均保留。工程包仅作授权设备验证；正式发布时须复核静态运行时的源代码及可重新链接材料，不把本包当作可公开分发的 v0.1。
