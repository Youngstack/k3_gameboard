# 制作端字体与渲染依赖

本仓库及 M1 设备包不捆绑字体、字体工具或 FBInk。render.py 只在主机读取字体轮廓，把原创新写文本渲染为灰阶像素；PGM、PNG 与浏览器预览不需要安装字体。

- **字体**：Noto Sans CJK SC Regular，锁定 2.004，PostScript 名 NotoSansCJKsc-Regular。TTC 可包含多地区字形，程序寻找 SC 字面，不接受 JP/TC 字面代替；也可用官方同版静态 SC OTF。
- **来源**：[上游发布 Sans2.004](https://github.com/notofonts/noto-cjk/releases/tag/Sans2.004)，[该版 SC Regular OTF](https://github.com/notofonts/noto-cjk/blob/Sans2.004/Sans/OTF/SimplifiedChinese/NotoSansCJKsc-Regular.otf)。
- **许可**：SIL Open Font License 1.1。实测字体内部版权栏标注 © 2014–2021 Adobe，许可栏标注 OFL 1.1。见 [上游许可说明](https://github.com/notofonts/noto-cjk/blob/Sans2.004/LICENSE)。未将字体本体或子集再分发。不要把私有字库、未知授权文件放进仓库或设备包。
- **首轮实测来源**：环境预装 /usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc，SC 索引 2，SHA-256 b76b0433203017ca80401b2ee0dd69350349871c4b19d504c34dbdd80541690a。不同打包方式的同版 OTF 与 TTC 独立记哈希；不预设两者或跨 FreeType 版本字节相同。
- **制作工具**：Python、Pillow（FreeType）和 fontTools。依赖固定在 [requirements-render.txt](requirements-render.txt)；验收清单另外记录实际 Python、Pillow、FreeType、fontTools 版本。该版 Pillow 包元数据标明 MIT-CMU，fontTools 标明 MIT，两者仅作主机构建依赖。

在 Python 3.12 虚拟环境安装制作依赖：python -m pip install -r assets/fonts/requirements-render.txt。Linux 有系统 TTC 时无需下载字库；其他系统从官方发布提取原始 SC 文件后运行：

~~~sh
python3 tools/render.py --font /path/NotoSansCJKsc-Regular.otf --out dist/proofs
~~~

也可用 DIANXI_FONT 指向该字体。不信任随意重命名的文件；从官方或经可信包管理器获取。缺字体、无许可标记、版本不符或缺字都会非零退出，不回退至方框字。
