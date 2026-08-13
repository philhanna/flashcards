# Styled Cards — Markdown Question/Answer Plan

## Goal

Let a card's `question` and `answer` be Markdown documents — headings, emphasis, lists,
code blocks, tables, and embedded images (`.png` at minimum, other raster formats where
Qt supports them) — instead of plain text. When the app is running, this content must be
*rendered* (formatted rich text, images shown inline), never displayed as raw Markdown
source.

## Current state

- `domain/card.py` — `Card.question` / `Card.answer` are plain `str`.
- `adapter/sqlite/sqlite_deck.py` — a deck is a single portable `.db` file with a `deck`
  table (title) and a `card` table (`question TEXT`, `answer TEXT`, `position`). No asset
  storage of any kind exists today.
- `adapter/ui/card_panel.py` — `CardPanel` shows question/answer in two `QLabel`s. Text is
  wrapped in a hand-built `<span style="...">` and passed to `QLabel.setText()`, using
  `QLabel`'s limited HTML4 subset purely to color-code by answer history (green/red).
  `QLabel` has no Markdown support and no way to load images into rich text.
- No other panel (`ButtonPanel`, `StatusBar`, `SummaryPanel`, `StatisticsTable`, ...)
  touches card content — only `CardPanel` needs to change.

## Design decisions

**1. Every question/answer string is Markdown, unconditionally — no per-card format
flag.** Plain prose is already valid Markdown, so every existing deck renders identically
to how it looks today (mod trivial edge cases like a literal `*` or `_` in a question,
which is an acceptable, rare tradeoff). This avoids a schema migration flag and a
dual-rendering code path.

**2. Images are stored *inside* the `.db` file, in a new `asset` table, and referenced
from Markdown with a custom `asset:` URI scheme** — e.g. `![cover](asset:sherlock.png)`.

Rejected alternative: reference images by filesystem path next to the `.db` file. Rejected
because (a) every deck today is a single portable file, and a companion directory breaks
that, and (b) resolving arbitrary relative/absolute filesystem paths taken from
deck content (which may be shared/downloaded from someone else) is a path-traversal /
local-file-disclosure risk — a crafted deck could otherwise read arbitrary files
reachable from the app (`![x](file:///etc/passwd)` or similar). Restricting image
resolution to a closed `asset:` namespace backed by an in-memory dict removes that attack
surface entirely.

**3. Rendering uses Qt's built-in Markdown support (`QTextDocument.setMarkdown()`,
available since Qt 5.14), not a third-party Markdown library.** This means swapping the
two `QLabel`s in `CardPanel` for a small `QTextBrowser` subclass, since `QLabel` cannot
render Markdown or host images at all.

## Schema migration

Additive only — no changes to `deck` or `card`:

```sql
CREATE TABLE asset (
    name      TEXT PRIMARY KEY,
    mime_type TEXT NOT NULL,
    data      BLOB NOT NULL
)
```

`SqliteDeck` checks `sqlite_master` for the table before querying it, so decks without an
`asset` table (i.e. every existing sample deck) simply load with zero assets — no
migration script needed for old files.

## Domain layer changes

- `domain/deck_asset.py` *(new)* — `@dataclass(frozen=True) class DeckAsset: mime_type: str; data: bytes`.
- `domain/deck.py` — add to the `Deck` ABC:
  ```python
  @property
  @abstractmethod
  def assets(self) -> Mapping[str, DeckAsset]: ...
  ```
- `domain/card.py` — no interface change. `question`/`answer` docstrings updated to say
  "Markdown source" instead of "text".

## Persistence layer changes

- `adapter/sqlite/sqlite_deck.py`:
  - `_load_assets(conn) -> dict[str, DeckAsset]` — returns `{}` if the `asset` table is
    absent; otherwise `SELECT name, mime_type, data FROM asset`.
  - Store as `self._assets`; expose via the new `assets` property.
  - Question/answer non-empty validation (`InvalidCardException`) is unchanged — it still
    validates the raw Markdown string is non-blank, not that it parses cleanly. Unresolved
    image references (typo'd asset name) are a rendering-time concern, not a load-time
    error — they should render as Qt's normal missing-image placeholder, matching how a
    browser treats a broken `<img>` tag.

## UI layer changes

- `adapter/ui/markdown_view.py` *(new)* — `MarkdownView(QTextBrowser)`:
  - Constructed with an asset lookup, e.g. `MarkdownView(get_asset: Callable[[str], DeckAsset | None])`.
  - `setReadOnly(True)`, `setOpenExternalLinks(False)`, `setOpenLinks(False)` — a deck's
    Markdown can contain link syntax; we render it but never navigate on click, since deck
    content is untrusted input.
  - Frameless, transparent-background styling (`setFrameShape(QFrame.Shape.NoFrame)` or
    keep `QFrame.Shape.Box` to preserve today's bordered look — visual call made during
    implementation) so it reads like the old `QLabel` rather than a text-edit widget.
  - Overrides `loadResource(resource_type, url)`:
    - if `url.scheme() == "asset"`: look up `url.path()` (or `.toString()` minus scheme)
      via the injected callable, return `QImage.fromData(asset.data)` wrapped as needed by
      `QTextDocument`'s resource cache.
    - any other scheme (`file:`, `http:`, `https:`, ...): return an empty `QVariant()` /
      `None` — refuse to load it. This is the enforcement point for the security decision
      in point 2 above.
  - `set_markdown(text: str, color: str | None = None) -> None`:
    ```python
    self.setMarkdown(text)
    if color:
        cursor = QTextCursor(self.document())
        cursor.select(QTextCursor.SelectionType.Document)
        fmt = QTextCharFormat()
        fmt.setForeground(QColor(color))
        cursor.mergeCharFormat(fmt)
    ```
    Applying the history color as a post-pass over the whole document (rather than trying
    to wrap arbitrary Markdown in a hand-built `<span>`, which is fragile once the content
    has block-level elements like headings or lists) keeps the green/red "last answered"
    behavior from `card_panel.py` working unchanged.

- `adapter/ui/card_panel.py`:
  - Replace `self._lbl_question` / `self._lbl_answer` (`QLabel`) with `MarkdownView`
    instances, each constructed with `lambda name: self._session_panel.session.current_card...assets.get(name)`
    or equivalent access to the current deck's assets.
  - `_update_text()` calls `set_markdown(card.question, color)` / `set_markdown(card.answer)`
    instead of building HTML and calling `setText()`.
  - `_question_html` / `_answer_html` helpers are removed; the color logic moves into the
    `color` argument passed to `set_markdown()`.
  - Visibility toggling (`setVisible(...)` on state change) and the `stretch=1` layout
    behavior in the constructor are unchanged.

## Authoring workflow (getting images into a deck)

There is no deck-editing GUI today — `File > Edit` (`main_window.py:do_edit()`) just shells
out `$TEXT_EDITOR` on the raw `.db` path, which was never meant for binary editing. Add a
small importer, e.g. a `scripts/add_asset.py` CLI or a
`flashcards-asset add <deck.db> <image.png> [--name NAME]` console script, that:

1. Reads the image file's bytes and MIME type (`mimetypes.guess_type`).
2. Creates the `asset` table if missing.
3. Upserts `(name, mime_type, data)`, where `name` defaults to the image's filename and is
   what deck authors reference as `asset:<name>` in a card's Markdown.

This is a small, separate deliverable — flagged here as a follow-up, not built as part of
this change.

## Testing plan

- `tests/adapter/test_sqlite_deck.py` *(extend)*:
  - A deck `.db` with an `asset` table populates `Deck.assets` with the expected
    `DeckAsset` entries.
  - A deck `.db` without an `asset` table (every existing sample deck) yields `assets == {}`.
- `tests/adapter/ui/test_markdown_view.py` *(new, `pytest-qt`)`*:
  - `set_markdown()` with `![x](asset:foo.png)` against a stub asset provider renders
    without raising and the image resource resolves.
  - `set_markdown()` with `![x](file:///etc/passwd)` or `![x](https://example.com/x.png)`
    does **not** load anything (`loadResource` returns empty for non-`asset` schemes).
  - History coloring: `set_markdown(text, color="#FF0000")` results in the document's
    character format having that foreground color.
- Manual check: build a `.db` with a Markdown question containing a heading, a list, and
  `![diagram](asset:diagram.png)`, run the app, confirm formatted text and an inline image
  appear — not raw Markdown source.

## Rollout / compatibility

- Fully backward compatible: every existing sample deck (plain-text question/answer, no
  `asset` table) continues to load and render identically, since plain text is valid
  Markdown and missing-table asset lookups just return `{}`.
- No changes to the `deck`/`card` schema; `asset` is a new, optional table.
- `pyproject.toml` needs no new runtime dependency — Markdown rendering and image display
  both come from `PyQt6` (`QTextDocument.setMarkdown`, `QTextBrowser`), which is already a
  dependency.
