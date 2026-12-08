# Сторонние компоненты

Сам BitShift под лицензией MIT — см. [LICENSE](LICENSE). Здесь перечислено всё остальное,
что попадает в загружаемые файлы, и на каких условиях.

*In English → [THIRD-PARTY.md](THIRD-PARTY.md)*

---

## macOS — `BitShift-macOS.zip`

Мак-приложение самодостаточное, поэтому несёт чужие бинарники внутри архива.

### FFmpeg — **GPL v3 или новее**

`ffmpeg` и `ffprobe` версии **9.1** лежат внутри
`BitShift.app/Contents/Resources/bin/`.

Бинарники взяты из статических arm64-сборок с [ffmpeg.martin-riedl.de](https://ffmpeg.martin-riedl.de/)
и собраны с ключами `--enable-gpl --enable-version3` вместе с `libx264`, `libx265` и `libsvtav1`.
**Сборка с такими опциями подпадает под GNU General Public License версии 3 или новее** —
а не под LGPL, под которой идёт сборка FFmpeg по умолчанию.

- Текст лицензии: [COPYING.GPLv2](COPYING.GPLv2) — копия едет и внутри приложения,
  рядом с этим файлом, в `BitShift.app/Contents/Resources/`
- Что об этом пишет сам проект: <https://ffmpeg.org/legal.html>
- Исходники FFmpeg 9.1 у апстрима: <https://ffmpeg.org/releases/ffmpeg-9.1.tar.xz>
  (либо <https://github.com/FFmpeg/FFmpeg/tree/n9.1>)

Бинарники собраны не здесь — это опубликованные arm64-сборки с ffmpeg.martin-riedl.de, статически
слинкованные с x264, x265, libaom, libdav1d, libvmaf и SVT-AV1. Тарбол выше — исходники самого FFmpeg, а не
дерево сборки того упаковщика; если нужны в точности соответствующие исходники этих
бинарников, спрашивать надо у него. BitShift их не патчит и не пересобирает.

**На сам BitShift это не распространяется.** Приложение не линкуется с `libav*` — оно
запускает `ffmpeg` и `ffprobe` отдельными процессами, ровно как это делал бы shell-скрипт.
Код приложения остаётся под MIT. Чего GPL действительно требует — чтобы вместе с
бинарниками FFmpeg шло указание на их лицензию и способ добраться до исходников. Ради
этого файл и написан.

Точные копии бинарников в каждом релизе закреплены по SHA-256 в
[`mac/build.py`](mac/build.py) (`TOOL_HASHES`) — скачанное можно сверить.

### Python и пакеты внутри приложения

Бандл несёт собственный интерпретатор и библиотеки, все под разрешительными лицензиями.
Список снят с самого бандла (`Contents/Resources/lib/python314.zip`), а не
с `requirements.txt`: py2app затягивает и транзитивные зависимости.

| Компонент | Версия | Лицензия |
|---|---|---|
| CPython | 3.14.10 | Python Software Foundation License |
| pywebview | 6.2.1 | BSD 3-Clause |
| bottle | 0.13.4 | MIT |
| proxy_tools | 0.1.0 | MIT |
| typing_extensions | 4.16.0 | PSF-2.0 |
| pyobjc-core | 12.2.2 | MIT |
| pyobjc-framework-Cocoa | 12.2.2 | MIT |
| pyobjc-framework-Quartz | 12.2.2 | MIT |
| pyobjc-framework-WebKit | 12.2.2 | MIT |
| pyobjc-framework-UniformTypeIdentifiers | 12.2.2 | MIT |

py2app 0.28.10 (MIT) собирает бандл, но внутрь не попадает.

---

## Windows — `BitShift.exe`

**Здесь ничего чужого не распространяется.** Exe — это только приложение, FFmpeg внутрь
*не* кладётся. Его ставите вы сами:

```
winget install Gyan.FFmpeg
```

Под какой лицензией окажется та сборка — вопрос между вами и её упаковщиком: BitShift её
не поставляет и не перераспространяет.

---

## Оговорка

Это личный инструмент, выложенный открыто, а не коммерческий продукт с юридическим
отделом. Всё выше прочитано прямо с флагов сборки поставляемых бинарников
(`ffmpeg -version`) и отражает обычное чтение этих лицензий. Заметите ошибку или
нехватку — заведите issue, поправки приветствуются.
