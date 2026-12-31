<h1 align="center"><img src="images/readme-hero.zh.svg" width="100%" alt="ForgeRecipes · 只写配方，不存二进制。"></h1>

<p align="center"><strong>把库的构建步骤交给配方，把版本和功能开关留给应用。</strong></p>

[English](README.en.md)　·　[配方目录](#guide-catalog)　·　[配置](#guide-configure)　·　[Aria SDK](#guide-aria-sdk)　·　[测试](#guide-tests)

只提供构建配方 · 不附带源码归档或二进制

<a id="guide-catalog"></a>

## 配方目录

目录包含 zlib、OpenSSL、curl、JSON、SQLite、Gumbo、QuickJS、sqlite_modern_cpp、doctest、Aria、Mira、nghttp2、nghttp3 和 ngtcp2。应用把版本锁和功能开关策略留在各自的仓库里。

`sqlite_modern_cpp` 保留历史上的依赖名，但源码取自仍在维护的 SQLiteCpp 项目，并用它自己的 CMake 工程构建且关闭 `BUILD_TESTING`，因此不需要补丁或生成的构建文件。

<a id="guide-configure"></a>

## 配置配方图

```python
from forgerecipes import make_sdk_config

CONFIG = make_sdk_config(http=True, tls=True, shared=False)
for recipe in CONFIG.recipes:
    print(recipe.name, "requires", ", ".join(recipe.requires) or "no other packages")
```

完成[本地安装](#guide-tests)后，用 Python 3.14+ 运行。按依赖顺序应输出 `json`、`openssl`、`mira` 和 `aria`。只要核心 SDK 时使用 `make_sdk_config(shared=False)`。功能通过命名参数选择，不要在 `aria_options` 里重复写 `-DARIA_BUILD_...` 定义。CMake 中要把 `HTTP ON TLS ON` 一起传入；拼错的布尔值会报错。

`make_config(names)` 组装请求的配方图和对应的公共 ForgeDeps 回调。`make_aria_recipe`、`make_mira_recipe` 和 `make_curl_recipe` 在不改变消费方锁文件的前提下选择库功能。QuickJS 解析器会替换其锁定的发布日期。补丁支持仅限经过审核的版本。SQLite 和 QuickJS provider 会校验官方发布信息和可用的源码摘要。

`forgerecipes.openssl.build_openssl(ctx)` 使用 ForgeDeps `BuildContext` 中精确的编译器、配置、SDK 和工具链。CMake 驱动保留上游集成的 Android、iOS、macOS、Linux、MSVC 和 MinGW 分支。macOS 原生 Release 与 Debug 构建已经过验证；仅保留分支和命令构造测试并不等于确立了新平台的结果。OpenSSL、curl 和 ngtcp2 通过记录在案的产物依赖发现要链接的库。配方构建器不会悄悄把 Clang 换成 GCC。

OpenSSL 的默认信任目录在 Unix 上是系统的 `/etc/ssl`，而不是私有的构建前缀，因此程序不设置 `SSL_CERT_FILE` 也能验证公网证书。系统的 `openssl.cnf` 不会被加载。Windows 没有这样的目录，由 Mira 读取系统根证书存储。

`make_mira_config(**features)` 返回 Mira 及其依赖，不含 Aria。当消费方锁文件固定了索引时，Aria、Mira、JSON、OpenSSL、zlib、nghttp2、nghttp3 和 ngtcp2 可以由[已发布的产物包](https://github.com/dqsjqian/ForgeDeps/blob/main/docs/PACKAGES.md)提供。即使应用不是 Release，依赖也按 Release 构建；只有 MSVC Debug 应用需要 Debug 依赖，也只有它会得到 Debug 依赖。

<a id="guide-aria-sdk"></a>

## 安装后的 Aria SDK

`cmake_dir()/AriaSdk.cmake` 为已安装 Aria SDK 的消费方提供 `forgerecipes_sdk(FILE lock ...)`。功能取值和可编辑的源码覆盖都是显式的。可选的 `aria::i18n` 和 `aria::app` 组件通过 Python 的 `i18n=True, app=True` 或 CMake 的 `I18N ON APP ON` 选择，它们不会引入额外的外部包。Qt 的库和头文件会按内容哈希；得到的 SDK 标识只影响 Aria 配方，不影响图中无关的库。

`recipe_input_files(name)` 记录相对包路径的实现、补丁、shim 和许可证输入。选项以及实际的编译器/SDK 标识也会进入构建指纹。JSON 是 header-only 的。编译型配方保留目标与配置标识。移动 Python 包的安装位置不会改变配方的构建标识。

<a id="guide-tests"></a>

## 本地验证

本地开发时，配合对应的候选检出：

```sh
python -m pip install -e ../ForgeDeps -e .
python -m unittest discover -s tests -v
```

提取来源和保留的许可证文本见 [NOTICE.md](NOTICE.md)。
[发行版](https://github.com/dqsjqian/ForgeRecipes/releases) · [ForgeDeps](https://github.com/dqsjqian/ForgeDeps)
