# vpl-cli

Find out which Vancouver Public Library (VPL) branch has a book on the shelf right now, from your terminal. Check one title, or every book on your Goodreads "Want to Read" shelf at once.

```console
$ vpl check "Piranesi" --author "Susanna Clarke" --branch dunbar --branch kerrisdale
Piranesi — Susanna Clarke
  2020 edition, 172 holds on 37 copies
  https://vpl.bibliocommons.com/v2/record/S38C7366461
    Dunbar Branch Library                    CHECKED_OUT  due 2026-12-04  [FIC FAN]
    Kerrisdale Branch Library                CHECKED_OUT  due 2026-12-10  [FIC FAN]
```

It reads VPL's public catalogue. It needs no library card or login, and it never places holds or changes anything. This is an unofficial tool, not made by or affiliated with the Vancouver Public Library.

## Quick start

```sh
# 1. Install uv (skip if you have it). On Windows, see the uv install page linked below.
curl -LsSf https://astral.sh/uv/install.sh | sh

# 2. Install the vpl command
uv tool install git+https://github.com/aaryan-rampal/vpl-cli

# 3. Check a book
vpl check "Project Hail Mary" --author Weir --branch central
```

## Install

You need [uv](https://docs.astral.sh/uv/getting-started/installation/) (or [pipx](https://pipx.pypa.io/)). uv installs a suitable Python for you, so you don't need Python already installed.

Run it once without installing:

```sh
uvx --from git+https://github.com/aaryan-rampal/vpl-cli vpl check "Dune" --author Herbert
```

Or install the `vpl` command:

```sh
uv tool install git+https://github.com/aaryan-rampal/vpl-cli
# or
pipx install git+https://github.com/aaryan-rampal/vpl-cli
```

Update later with `uv tool upgrade vpl-cli` (or `pipx upgrade vpl-cli`).

## Usage

Every command checks all branches unless you pass `--branch` (`-b`). A branch can be its code (`DUN`) or part of its name (`dunbar`, `"west point"`); repeat the flag for several branches.

### Check one book

```sh
vpl check "The Remains of the Day" --author Ishiguro
vpl check "The Remains of the Day" -a Ishiguro -b dunbar -b kerrisdale
```

It lists every matching English edition with its hold queue and each copy's branch, status, due date and call number. Copies that are on the shelf (`AVAILABLE`) come first.

### Check your Goodreads shelf

Export your library from Goodreads (**My Books → Import and export → Export library**), then:

```sh
vpl goodreads goodreads_library_export.csv -b dunbar
vpl goodreads goodreads_library_export.csv --shelf books-i-own --on-shelf
```

This prints one line per book: page count, hold queue, and either the branches where it's on the shelf, the next due date, or that the library doesn't have it. `--shelf` takes `to-read` (the default), `read`, `currently-reading`, or any custom shelf. `--on-shelf` hides books that aren't on a shelf right now.

Each line prints as soon as that book is checked. To be gentle on VPL's servers, the tool sends at most one request per second, which works out to 2 to 4 seconds per book (about 10 minutes for 200 books). VPL temporarily blocks clients that send too many requests. If that happens, the tool retries twice and then stops with a message; wait 15 to 30 minutes before running it again. With `--json`, `goodreads` prints one JSON object per line ([JSON Lines](https://jsonlines.org/)).

### Search the catalogue

```sh
vpl search "foundation asimov"
vpl copies S38C739451 -b CEN
```

`search` shows record IDs with system-wide on-shelf, total and hold counts (at most 25 results). `copies` lists every copy of one record ID.

### Options

- `--json` prints JSON instead of text, for scripts.
- `--format` filters by format. It defaults to `BK` (print books). Other codes include `EBOOK`, `AB` (audiobook CD), `GRAPHIC_NOVEL` and `DVD`; `--format ''` means every format.

## How matching works

`check` and `goodreads` search the catalogue for the title and author surname. They keep English records whose title words match exactly, ignoring Goodreads series notes like `(The Lord of the Rings, #2)`, subtitles, punctuation and words like "the" and "of". They also require the author's surname to be close, so Dostoevsky matches Dostoyevsky. That means *Foundation* won't match *Foundation and Empire*. It also means a book catalogued under a different title can be missed. If `check` finds nothing, try `vpl search`.

## Copy statuses

| Status | Meaning |
|---|---|
| `AVAILABLE` | On the shelf |
| `CHECKED_OUT` | Borrowed; shows the due date |
| `ON_HOLD` | Set aside for someone's hold |
| `IN_TRANSIT` | Moving between branches |
| `UNAVAILABLE` | Missing, in processing, or in transit to fill a hold |
| `ON_ORDER` | Ordered, not yet in the collection |

## Branch codes

| Code | Branch | Code | Branch |
|---|---|---|---|
| `BRI` | Britannia | `KER` | Kerrisdale |
| `CAR` | Carnegie Reading Room | `KIT` | Kitsilano |
| `CEN` | Central | `MPL` | Mount Pleasant |
| `CHA` | Champlain Heights | `NCS` | nə́c̓aʔmat ct Strathcona |
| `DUN` | Dunbar | `REN` | Renfrew |
| `FHL` | Firehall | `TSN` | Terry Salman |
| `HAS` | Hastings | `WPG` | West Point Grey |
| `JFS` | Joe Fortes | | |

Other branches, such as Collingwood, Kensington or South Hill, work by name: `-b collingwood`.

## Logs

Each run writes a timestamped log to `~/.local/state/vpl/logs/` (or `$XDG_STATE_HOME/vpl/logs/`), and to stderr. Set `VPL_LOG_DIR` to change the folder and `LOG_LEVEL=DEBUG` to log every request.

## Development

```sh
git clone https://github.com/aaryan-rampal/vpl-cli
cd vpl-cli
uv sync
uv run ruff check && uv run ruff format --check && uv run ty check && uv run pytest -q
```

Tests don't use the network. The catalogue data comes from the BiblioCommons gateway that VPL's website uses (`gateway.bibliocommons.com/v2/libraries/vpl`), which isn't a documented public API and may change.

## License

MIT
