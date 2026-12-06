# DATA_STRATEGY.md —— 见 docs/DATA_STRATEGY.md

**战略正文在 [`docs/DATA_STRATEGY.md`](docs/DATA_STRATEGY.md)。** 根目录这一份只是指针，不重复内容。

为什么分两处：`deploy_release.sh` 只整棵替换 `medradar/tools/docs/deploy` 四棵树，根目录文件不会进 release。
把正文放在 `docs/` 里，服务器上的 release 才读得到——"战略已持久化"必须在**运行时**也成立，而不只在 git 里成立。
