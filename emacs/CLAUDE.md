# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Overview

GNU Emacs 31.1 (Fedora's `emacs-pgtk` rpm: GTK3/pgtk,
`--with-native-compilation=aot`, `--with-modules`, `--with-sqlite3`,
`--with-tree-sitter`) configuration — 31.1 since the Fedora 45 upgrade in
2026-11; notes below that say "Emacs 30" predate it and have not all been
re-checked. A single `init.el` using the built-in
`package.el` (GNU/NonGNU ELPA + MELPA + `package-vc-install` for Git-only
packages). No use-package, no literate org config — packages are loaded with
plain `require` and configured imperatively, with a long comment above each
section explaining *why* it is written that way. Keep that style: when changing
a section, update its comment; when adding one, write the rationale down.

## Deployment

The real file lives in this repo; `~/.emacs.d/init.el` is a symlink to it.
Everything else under `~/.emacs.d/` (`elpa/`, `eln-cache/`, …) is generated.
Edit here, then restart Emacs or `M-x load-file`.

`init.el` is self-bootstrapping: on startup it installs any missing package —
archive packages via the `required-packages` list, Git-only packages via
`package-vc-install` (claude-code-ide, emacs-codex-ide, rainbow-csv,
emacs-zulip, dired-sidebar, org-sidebar, all-the-icons-dired, insert-uuid,
pgmacs, foxglove-themes — and Org itself, see below). To add a package, add it
to the right one of those two mechanisms, not just a `require`.

**Gotcha:** `package-vc-install` names the package after the *repository*, so
the codex and zulip packages are `emacs-codex-ide` and `emacs-zulip` even
though their features are `codex-ide` and `zulip`. Guard installs on the
package name or the package reinstalls on every startup.

## Load order (deliberate — don't append blindly)

1. `tool-bar-style` before any frame renders
2. Package archives + keyring bootstrap (`gnu-elpa-keyring-update`, with
   signature checking relaxed only for that one install)
3. Package installation: the compat guard, then **Org from Git `main`**, then
   the archive list, then the `package-vc-install` block. Org goes first so the
   org-dependent archive packages byte-compile against the Org they will run
   on (see "Org is Git `main`" below).
4. `exec-path-from-shell` (window-system/daemon only) — GUI Emacs otherwise
   misses `~/.local/bin` (the `claude` CLI) and other shell PATH entries.
   `exec-path-from-shell-arguments` is **nil**, not the default
   `("-l" "-i")`: PATH lives in `~/.zshenv` (sourced by every zsh invocation),
   so a bare `zsh -c` sees it without loading `~/.zshrc` — oh-my-zsh, compinit,
   zinit, nvm and fastfetch. That turns a 150ms–1s shell call (which tripped
   exec-path-from-shell's own "execution took … ms" warning past its 500ms
   `exec-path-from-shell-warn-duration-millis`) into ~2ms. If PATH ever moves
   back into `~/.zshrc`, this must go back to `("-l" "-i")`.
5. `compat` **before** anything pulls in `transient` — transient uses macros
   (`static-when`) that ship in compat but not in Emacs 30.x. Emacs 30 also
   ships a *stub* `compat` (30.2.9999) that package.el counts as built-in, so
   `package-installed-p` lies about it: the bootstrap has a separate guard that
   installs compat from its archive descriptor whenever `package-alist` lacks
   it, and `package-upgrade-all` silently skips it — upgrade by hand with
   `package-install-upgrade-built-in` bound to `t`. That guard now sits
   *ahead* of the `required-packages` loop (step 3), since Org `main` also
   declares `(compat "31")`.
6. Feature sections

## Deliberately NOT `require`'d at startup

- **agent-shell** (MELPA; pulls `acp` + `shell-maker`) — ACP client for
  Claude/Codex/etc. in a native buffer, a third agent front end beside
  claude-code-ide and codex-ide. Autoloaded; `C-c A` runs `agent-shell`, and
  its settings (login auth for both agents, fork history restore) sit in
  `with-eval-after-load`. It talks to npm-installed ACP adapters
  (`claude-agent-acp`, `codex-acp` in `~/.local/bin`), not to the CLIs.
- **eca** (MELPA, Editor Code Assistant) — same rule as ghostel: the `eca`
  server binary is not installed, so the first `M-x eca` (`C-c E`) downloads
  and caches it; a `require` must not move that fetch into startup. Providers
  are configured inside ECA (`/login` or API-key env vars), not in init.el.
- **whisper.el, earwig** (both `package-vc-install`; whisper's repo is
  `whisper.el`, so its install spec names the package explicitly) — speech
  input. whisper.el (`C-c r`) builds whisper.cpp and downloads its model on
  the first `whisper-run`, so it stays autoloaded. `earwig-mode` is **not**
  turned on at startup: its Linux code is untested upstream and it needs sox
  plus an Orukeet speech server (`~/.local/share/orukeet`, port 18178);
  enable it by hand once `earwig-check-setup` passes.
- **pdf-tools** — `(pdf-loader-install)` defers the one-time `epdfinfo` build
  (poppler + glib headers) until the first PDF opens. Adding
  `(require 'pdf-tools)` triggers that build at every startup — don't.
- **vterm** — its module-compile prompt in the minibuffer can abort daemon
  startup; autoloads are enough.
- **ghostel** — same rule as vterm for the same reason: its libghostty-vt
  module is fetched on first `M-x ghostel`, so only the `C-c t` binding is set.
- **treemacs, calfw** — both fully autoloaded. treemacs also reads its
  persisted workspace lazily; calfw's sources are built inside
  `os-calfw-open`, not at load time.
- **magit, zulip, the theme packs (solarized/doom-themes), olivetti /
  writeroom / darkroom** — all autoloaded; only entry-point keybindings are set.
- **pgmacs** — its entry points (`pgmacs`, `pgmacs-open-string`,
  `pgmacs-open-uri`) are autoloaded; a `require` would load pg-el/peg/widget
  at startup for an on-demand client. Its `pg` dependency comes from MELPA via
  `required-packages`, so `package-vc-install` resolves nothing itself. The
  install byte-compiles pgmacs's `test/` files too, which fail on a missing
  `keycast` — expected, nothing loads them.

## Architecture notes

- **Two LSP clients coexist on disjoint major modes** — this is intentional:
  - *eglot* (built-in) drives TeX via digestif (`/usr/bin/digestif`, hardcoded
    because desktop-launched Emacs lacks the login PATH).
  - *lsp-mode* drives Python (basedpyright via the `lsp-pyright` package,
    `uv tool install basedpyright`; multi-root disabled so each project's
    server sees only its own venv — delete `.lsp-session-v1` if that ever
    regresses), Julia (JETLS, hand-registered client, `jetls` on PATH via
    juliaup, needs Julia ≥ 1.12.2), and R (attaches to ESS's `ess-r-mode`).
  - *corfu* is the only completion UI for both (`lsp-completion-provider :none`
    keeps lsp-mode from trying company); eldoc + eldoc-box render docs.
- **Minibuffer stack**: vertico + orderless + marginalia + consult + embark
  (plus cape behind the in-buffer capfs). All ride `completing-read` — no
  helm/ivy. `completion-styles` is `(orderless basic)`, which corfu consults
  too, so LSP completion shares the matching. Conservative bindings: `C-s`
  stays isearch (consult-line is `M-s l`), `C-x C-r` stays recentf-open.
  xref results route through `consult-xref`. which-key is the Emacs 30
  built-in, not the package.
- **Python IDE** = lsp-mode/basedpyright (above) + yasnippet (enabled per
  prog-mode buffer; `lsp-enable-snippet` is t and needs it in *all* LSP
  buffers) + yasnippet-capf (snippets as corfu candidates, python buffers) +
  dap-mode/debugpy for debugging (`dap-python` is required inside the
  python-mode hook, **not** at startup — it drags in treemacs; debugpy must be
  importable by the project interpreter: `uv add --dev debugpy`) + consult-lsp
  (remapped over `lsp-treemacs-errors-list` / `xref-find-apropos`). Projects
  are uv-managed (`.venv/` auto-detected by lsp-pyright); envrc-global-mode at
  the **end** of init.el (deliberate — envrc must hook last) adds buffer-local
  direnv envs, guarded on the `direnv` binary. Modelled on
  blog.serghei.pl/posts/emacs-python-ide/ with company→corfu, pyenv→uv swaps.
- **R IDE** = ESS (editing/console) + lsp-mode (`languageserver`) + Air
  format-on-save (`reformatter`-defined `air-format-on-save-mode`, guarded on
  `executable-find` so machines without Air no-op) + quarto-mode for `.qmd`
  (autoloads only). `ess-use-flymake` is nil — languageserver's lintr would
  otherwise double-report. R is Fedora's rpm; `languageserver` lives in the
  user library, and its `fs` dependency needs `libuv-devel` to build.
- **Julia REPL** = julia-repl (`julia-repl-mode` on `julia-mode-hook`, vterm
  backend) — the send-to-REPL counterpart of ESS for R; JETLS stays the only
  completion/xref source. Chosen over julia-snail, whose session-fed
  completion/xref backends would compete with lsp-mode's.
  `julia-repl-switches` is `--project=@.`, so the REPL takes the nearest
  `Project.toml`, the same rule JETLS uses. The *version* is juliaup's default;
  no project has a directory override. `~/.julia/bin/{jetls,runic,git-runic}`
  are hand-pointed at the juliaup launcher (`julia_cmd=~/.juliaup/bin/julia`) so
  they follow that default and survive `juliaup update`; any `Pkg.Apps` install
  regenerates them pinned to an exact Julia, which juliaup later deletes, so
  repeat the edit afterwards. Known limit, accepted: on Julia 1.13.3 a buffer
  with `using Pluto` and `Pluto.ru` freezes the whole JETLS server until it is
  restarted (Aug checkout and the 2026-10-26 release alike); other packages
  tested are fine.
- **JETLS package loading**: analysis runs on open and on didSave, never on
  didChange, and analysis is what loads packages, so a new `using Pkg` has no
  `Pkg.` completion or hover until then. `my-julia-analyse-new-imports`
  (`lsp-on-idle-hook`) re-sends didSave when the using/import lines change;
  JETLS analyses the text in the notification, so nothing is written to disk
  and Runic does not run. Text that does not parse is not analysed. Don't test
  completion with `lsp-completion-at-point` in `--batch`: it returns 0
  candidates there even when the server replied, so use a daemon.
- **Julia formatting** = Runic, but reached *through* JETLS, not directly:
  JETLS defaults to `formatter = "Runic"` and shells out to the `runic`
  executable, so `before-save-hook` just calls `lsp-format-buffer`. Unlike R's
  Air there is no `reformatter-define` here — that would be a second formatting
  route over the same buffer. Double-guarded on `lsp-feature?` and
  `executable-find` so buffers with no server, and machines without Runic, skip
  formatting instead of failing the save.
- **org-roam** indexes `~/slimer` (the academic repo; db at
  `~/slimer/.org-roam.db`) and needs a SQLite backend. Fedora's `emacs-pgtk`
  is built `--with-sqlite3`, so EmacSQL uses the built-in backend
  (`emacsql-sqlite-builtin`); the `sqlite3` module package was dropped in
  2026-10. On an Emacs built without `--with-sqlite3`, add `sqlite3` back to
  `required-packages` (it compiles on first load and needs libsqlite3 dev
  headers) or org-roam fails at startup. The `safe-local-variable-values`
  whitelist for `~/slimer/.dir-locals.el` must stay **before**
  `org-roam-db-autosync-mode`: enabling it syncs synchronously and runs
  `hack-local-variables` on each changed note, so a later whitelist brings
  back the "may not be safe" prompt at startup.
- **Bibliography stack** (citar, citar-org-roam, org-roam-bibtex, org-roam-ui,
  org-roam-ql) sits *after* the `~/org-mode/org-config.el` load, and must stay
  there: that file owns the path to `bibliography.bib` (it sets
  `org-cite-global-bibliography`, `bibtex-completion-bibliography`, and
  `citar-bibliography`), and `org-roam-bibtex-mode` parses the `.bib` as it
  turns on. Two non-obvious settings: `orb-roam-ref-format` is forced to
  `org-cite` because ORB otherwise writes org-ref `cite:` syntax into
  `ROAM_REFS`, and `citar-org-roam-mode` — not ORB — is what owns citar's notes
  source (ORB only reaches for the retired `citar-open-note-function`, finds it
  unbound, and skips it, so both modes can be on).
- **org-ref is installed for BibTeX acquisition/cleaning only, not citations.**
  Citations stay org-cite + citar; org-ref's competing `cite:` links must stay
  out of the notes (hence `orb-roam-ref-format` remains `org-cite`). It is left
  autoloaded — every entry point used (`doi-utils-add-bibtex-entry-from-doi`,
  `org-ref-clean-bibtex-entry`, `arxiv-add-bibtex-entry`, `isbn-to-bibtex`, …)
  has an autoload cookie, and `require`-ing it would install its link types and
  pull citeproc/ox-pandoc/request/avy at startup for nothing. Its optional
  `org-ref-helm.el` / `org-ref-ivy.el` fail to byte-compile on install because
  neither UI is present — expected, nothing loads them.
- **Calendar ↔ org agenda**: `~/org-mode/org-config.el` (agenda files,
  capture, refile — lives in the org repo, not here) is loaded at startup
  when present; `C-c a` opens the agenda. A bootstrapped `~/.emacs.d/diary`
  holds nonmarking `os-diary-holiday-entry`/`org-diary` sexps: holidays and
  diary lines appear in the agenda (`org-agenda-include-diary`), `d` in the
  calendar lists a date's org entries, `c` jumps calendar → day's agenda
  (mirror of org's built-in agenda → calendar `c`).
  **Do not put org's own `org-calendar-holiday` in the diary.** Since org 9.7
  it reads `org-agenda-current-date`, which only org-agenda binds; reached from
  the calendar side (`d`, `M-x diary`) that is nil, so `calendar-check-holidays`
  runs the whole holiday list with `displayed-month` nil and *Warnings* fills
  with one "Bad holiday list item" per entry in `calendar-holidays`. Note the
  symptom is silent until `org-agenda` is loaded — before that the variable is
  merely void and the error is swallowed. `os-diary-holiday-entry` (init.el)
  takes `org-agenda-current-date` **or** diary-lib's `date`, both via `boundp`
  because neither symbol is globally special.
- **calfw** is a *second* calendar, not a replacement: `calendar` keeps the
  diary, holidays and date arithmetic (and its keymap), calfw gives the month
  grid with entry text in the cells. `C-c v` (`os-calfw-open`) merges the
  org-agenda and diary sources into one buffer; `calfw-org-open-calendar` /
  `calfw-cal-open-diary-calendar` remain for single-source views. Uses the
  calfw 2.0 `calfw-` names — pre-2.0 recipes with the `cfw:` prefix need
  `calfw-compat`, which is not loaded. calfw cannot be exercised in
  `--batch`: it blends colours against `(face-foreground/background 'default)`,
  which are `unspecified-fg`/`unspecified-bg` with no frame, and dies in
  `color-rgb-to-hex`. That failure is batch-only — check it in a real frame.
- **Two file trees, deliberately**: dired-sidebar (`C-x C-n`) is a Dired
  buffer, one directory at a time, with nerd-icons wiring; treemacs
  (`C-x t …`) is the persistent multi-project workspace with its own state
  file and git decoration, and does its own icons. treemacs was already on
  disk as a dap-mode dependency (dap-mode's UI is built on it) — it is now
  named in `required-packages` so it is owned rather than inherited.
  `treemacs-git-mode` is `simple`, the pure-Elisp mode, so a machine without
  Python 3 on PATH degrades instead of erroring; `deferred` needs Python 3.
- **Two terminals, deliberately**: vterm (libvterm) stays because
  claude-code-ide and julia-repl are built on it; ghostel (`C-c t`) wraps
  libghostty-vt for what libvterm cannot do — Kitty keyboard/graphics
  protocols, synchronized output, OSC 8 hyperlinks, desktop notifications.
  ghostel needs no build toolchain: the module is a prebuilt download.
- **mu4e** is optional (`(require 'mu4e nil :noerror)`) — a missing system
  package must never break startup. Mail flow: OfflineIMAP → `~/.maildir` →
  `mu` index → mu4e; sending via msmtp. This repo also holds `offlineimaprc`,
  `offlineimap.py`, `msmtprc` (symlinked to `~/`); credentials live outside the
  repo in `~/.keys/`. Gmail locale is UK English: real trash is
  `[Gmail].Bin`, and the user-created `[Gmail]/Trash` label is a decoy —
  don't "fix" the trash folder. `mu4e-maildir-shortcuts` mirrors the Gmail
  label set; add a line when a label is added.
- **zulip** reads `~/zuliprc` (undotted — where zulip-terminal saves it), and
  carries an advice-based workaround (`zulip--prefer-delivery-email`) for an
  upstream bug on realms that restrict email visibility. Remove it only if
  upstream starts preferring `delivery_email`.
- **smudge** OAuth is advised (`smudge--auth-bounded`): upstream's flow
  blocks Emacs in an unbounded wait for the browser callback and leaves a
  stuck in-progress flag on C-g that re-freezes Emacs from the poll timer.
  The advice adds a 120s timeout and full cleanup. Remove it only if
  upstream bounds the wait and clears the flag itself.
- **forge + org-sync share one GitHub token.** forge is `require`d inside
  `with-eval-after-load 'magit`, so it stays out of startup. Its database uses
  EmacSQL's built-in SQLite backend. org-sync (MELPA, unmaintained since 2018)
  has no autoload cookies, so `org-sync` and `org-sync-import` are autoloaded
  by hand, and its github and gitlab backends are `require`d after the core,
  which never loads them. Its GitHub auth never fires: url.el only reads
  `url-basic-auth-storage` on a 401 challenge, which GitHub no longer sends,
  and GitHub has also dropped password auth. `os-org-sync-github-bearer`
  advises `org-sync-github-url-retrieve-synchronously` to send forge's
  auth-source token (`api.github.com`, login `USER^forge`) as a Bearer
  header. Without that entry the advice does nothing and requests stay
  anonymous.
- **doom-modeline custom segment**: `os-emacs-logos` is prepended to a
  redefined `main` modeline. The two segment lists in
  `doom-modeline-def-modeline` mirror doom-modeline's upstream default — if
  doom-modeline updates its defaults, re-sync those lists by hand.
- **Org is Git `main` (10.0-pre), not the bundled 9.7** — installed with
  `package-vc-install` as package `org` (savannah org-mode.git) purely to get
  `org-latex-preview` (abode.karthinks.com/org-latex-preview/), which only
  exists there until Org 10.0. `org-latex-preview-mode` is on in every org
  buffer, with live previews, guarded on `locate-library` so a stock Org is a
  no-op. Traps: the install guard is `(assq 'org package-alist)` because
  `package-installed-p` is t for built-in Org; `package-vc-allow-build-commands`
  must contain `org` (a global setq, so `package-vc-upgrade` also re-runs
  `make autoloads`) or the checkout lacks its own org-loaddefs/org-version and
  the built-in ones get loaded — a mixed install; and the upstream recipe's
  nested `:make '(…)` quote is wrong. After the switch, or after a big Org
  upgrade, run `M-x package-recompile-all` so org-roam/citar/org-ql/etc. drop
  .elc compiled against the old Org's macros. Do not install org-fragtog or
  org-latex-impatient — they fight `org-latex-preview-mode`.
- **Themes**: four packs installed (ef-themes, solarized, doom-themes,
  foxglove-themes) plus Emacs' bundled `leuven`/`leuven-dark`; one theme
  active — `ef-elea-light` (since 2026-10-30; `leuven-dark` before it, whose
  setup below is kept intact), loaded at the end of the themes section, which
  is the *only* place the active theme is set.
  `custom-enabled-themes` was deleted from the trailing Custom block on purpose:
  that block runs last and its setter disables every other theme, so a value
  there silently reverted the `load-theme` above it. If Custom writes it back,
  delete it again. `ef-themes-to-toggle` holds the `ef-elea-light`/`-dark` pair.
  Themes stack rather than replace — `disable-theme` before `load-theme`.
  foxglove is a Modus derivative like ef, so the shared `modus-themes-*`
  settings below reach it: heading sizes are kept, but the ef palette overrides
  (blue band on level 1) are undone for foxglove by restating its own
  `bg-heading-1`/`fg-heading-1`/`overline-heading-1/2` in
  `foxglove-themes-palette-overrides`, which Modus consults before the common
  overrides. Those four values match foxglove's default heading styles
  (`band`/`rule`); change them together.
- **ef-themes org styling** (themes section, modelled on leuven): scaled title
  (1.6) and headings, overline rules on levels 1–2, blue band on level 1, plus
  a red band on the `:PROPERTIES:` drawer and a purple one on the `#+title:`
  header lines. Three mechanisms, in ascending order of how much they can break:
  - `ef-themes-headings` and `ef-themes-common-palette-overrides` — *not* ef
    variables: since ef-themes 2.0 the pack derives from modus-themes and
    aliases them onto `modus-themes-*`, so they reach every ef theme without
    editing any `ef-*-theme.el`. Use semantic palette names (`bg-blue-subtle`,
    `blue-cooler`, `border`) in the overrides, never hex — that is what keeps
    one setting correct in all 38 themes, light and dark.
  - `os-ef-themes-org-header-faces` on `enable-theme-functions` — the header
    block's faces are foreground-only in modus, so no palette override reaches
    them. Three traps it avoids: `ef-themes-post-load-hook` only fires from
    ef-themes' own commands (plain `load-theme` skips it);
    `ef-themes-with-colors` `eval`s its body dynamically, so a function's
    lexical args are invisible inside it — use `ef-themes-get-color-value`;
    and `custom-theme-set-faces` alone does **not** apply anything, because
    `enable-theme` recalculates faces from the `theme-settings` snapshot it
    takes *before* running `enable-theme-functions` — hence the explicit
    `custom-theme-recalc-face` sweep. Omitting it fails only on frames that
    already exist, i.e. the whole of a normal GUI session, while any *new*
    frame looks correct — so don't verify theme faces by making a frame to
    inspect; probe the initial frame (`emacs --eval …`, no `--batch`).
    It writes with `custom-theme-set-faces` (attributed to the theme, so
    `disable-theme` reverts) rather than `custom-set-faces` (which would leak
    into whatever theme is loaded next).
  - a `font-lock-add-keywords` rule for `#+filetags:` — org hands only
    title/subtitle/author/email/date to the document faces; everything else,
    including every `#+begin_src`, falls to `org-meta-line`, so banding that
    face is not an option.
  - `org-fontify-whole-heading-line` is t and `:extend t` is on the banded
    faces; without those the rules and bands stop at the end of the text.
- **leuven-dark mode-line** (`os-leuven-dark-mode-line-faces`, also on
  `enable-theme-functions`): leuven-dark keeps a light tan mode-line while its
  `success`/`warning`/`error` are tuned for its dark buffers, so doom-modeline
  segments and nerd-icons drew at ≤2.3:1 (magenta on orange). The hook gives
  the bar a dark background and lifts `warning` to `#6f8cff`. Trap: for a
  non-`user` theme, `custom-theme-set-faces` silently drops faces the theme
  does not already style (e.g. `doom-modeline-*`). `os-custom-theme-apply-faces`
  (init.el) records *and* applies such faces — use it for any new override
  (don't bind `custom--inhibit-theme-enable` instead — that sets
  `saved-face`, which Custom would later save). Sibling hooks, sharing one palette — keyword
  yellow `#ffff0b` (TODO chips, selected candidate, level-2 heading text),
  teal `#06c8cf` (level-3 text), cyan `#06ffff` (vertico match patches; mixed
  35% into the background, `#1a6e75`, for the level-1 band), SeaGreen3 `#43cd80` (cursor and minibuffer prompt):
  - `os-leuven-dark-org-faces` restyles org headings 1-3, replacing
    leuven-dark's near-invisible grey bands: level 1 a translucent cyan band
    with white text and a `#06ffff` overline, levels 2-3 plain-background text in
    yellow / teal. It also turns `org-todo` (shipped
    ~1.3:1 teal) into a yellow chip, and restyles DONE items (`org-done`,
    `org-headline-done`) to recede by italic light grey and a grey chip,
    since leuven-dark's dim greys vanish on a band. Bands must carry *light*
    text: `hl-line`'s overlay background beats a text-property background,
    so a band with dark text blanks out on the cursor line. Anything yellow
    is therefore a foreground under `:inverse-video` with dark text.
  - Task statuses are filled chips, one colour each (TODO yellow, NEXT
    LightSkyBlue, WAIT orange, HOLD pink, DONE SeaGreen3, CANCELLED grey
    struck through), mapped by `org-todo-keyword-faces` in init.el onto
    `os-org-todo-*` faces that inherit `org-todo`/`org-done` under other
    themes. The keywords themselves live in `~/slimer/org-config.el` — add a
    keyword to both places.
  - `os-leuven-dark-comment-faces` lifts comments to `#9a969e` (the
    alternative leuven-dark's own source notes; global, all modes) and org
    tags to `#a9a5ad` — both were too dark to read, e.g. in `@@comment:…@@`.
  - `os-leuven-dark-cursor-face` makes the cursor SeaGreen3 `#43cd80` (same
    value in Emacs' X11 names and xcolor's `x11names`), replacing an
    orange-red that blended with the region and links.
  - `os-leuven-dark-minibuffer-faces` makes `vertico-current` a yellow bar
    (inverse video again, so orderless/marginalia foregrounds become readable
    patches; the match faces — `completions-common-part`, `orderless-match-face-0..3`
    — are vivid cyan/pink/green/orange so those patches are bright) and the
    minibuffer prompt dark on solid SeaGreen3 instead of
    leuven-dark's `#0628ff` blue; `highlight` itself is left alone.
- The trailing `custom-set-variables` block is owned by Custom (it records
  `package-vc-selected-packages`); leave it as the single instance at the end.

## Validation

`init.el` has no test suite. Verify changes load cleanly in batch mode:

```bash
emacs --batch -l ~/.emacs.d/init.el \
  --eval '(message "INIT OK: doom=%s corfu=%s roam=%s" (bound-and-true-p doom-modeline-mode) (bound-and-true-p global-corfu-mode) (featurep (quote org-roam)))'
```

Batch mode skips `exec-path-from-shell`, GUI/font setup, and the
`display-graphic-p`-guarded pieces, so it validates syntax and package loading,
not appearance. For visual changes, open Emacs and check `*Messages*`.
Native-comp warnings are logged to `*Native-compile-Log*` and appended to
`*Warnings*` without popping it (report style is `silent` — deliberate; see
the comment at the top of `init.el`). A long list of "function … is not known
to be defined" lines there after an Emacs upgrade is the one-off recompile into
a fresh `eln-cache/<version>`, not a fault.

Emacs 31's "Missing `lexical-binding` cookie" warning is suppressed for exactly
two rpm-owned site-start files (`asy-init.el`, `cmake-init.el`) via
`warning-suppress-log-types` at the top of `init.el`. site-start loads before
both init files, so this works only because GUI startup queues early warnings
until after init; a daemon prints them immediately and still shows the two.

The same warning is also silenced for any cookie-less file under
`temporary-file-directory` — the throwaway `/tmp/*.el` scripts agents (codex)
`load` through `emacsclient`. Suppression types match the file name with
`equal`, so a directory cannot be listed; instead
`internal--get-default-lexical-binding-function` is set to
`os-default-lexical-binding`, which suppresses the type around the stock
function for temp files only. The dialect is unchanged (dynamic), and files
anywhere else still warn.

## System Dependencies

| Feature | Dependencies |
|---------|-------------|
| vterm native module | cmake, libtool, C compiler |
| ghostel native module | none to build — prebuilt libghostty-vt binary downloaded on first `M-x ghostel`; needs `--with-modules` and network on first run |
| treemacs git decoration | `git`; `treemacs-git-mode` `deferred` additionally needs Python 3 (`simple` is set here and needs neither) |
| pdf-tools (epdfinfo) | poppler + glib dev headers, build toolchain |
| org-roam | none — SQLite is built into Fedora's `emacs-pgtk` (`--with-sqlite3`) |
| claude-code-ide / codex-ide | `claude` / `codex` CLIs on PATH |
| agent-shell | ACP adapters: `npm install -g @agentclientprotocol/claude-agent-acp @agentclientprotocol/codex-acp` (npm prefix `~/.local`, no sudo); login via the CLIs' existing auth |
| ECA | none to build — `eca` server binary downloaded and cached on first `M-x eca` (or put `eca` on PATH / set `eca-custom-command`); network on first run |
| whisper.el dictation | ffmpeg (with `pulse` input); whisper.cpp built in `~/.emacs.d/.cache/whisper.cpp` (whisper.el's own clone + `cmake -B build && cmake --build build -j`) with `models/ggml-base.bin` — rebuilt by whisper.el itself if missing (git, cmake, g++) |
| ECA server | `~/.emacs.d/eca/eca` (+ `eca-version`), fetched by eca-emacs's own downloader, which also upgrades it when a newer release exists |
| earwig dictation/commands | `sox` (`sudo dnf install sox`; ffmpeg works without streaming), curl, Orukeet speech server in `~/.local/share/orukeet`: `uv venv --python 3.12 .venv`, `uv pip install` the v0.1.1 wheel + `local-server-requirements.txt`, `curl` `examples/local_server.py`, `.venv/bin/orukeet install --device cpu --cache ./orukeet-cache --output installation.json` (~700 MB model + runtime) |
| TeX LSP | digestif (ships with TeX Live), `/usr/bin/info` + latex2e.info for docs |
| Python LSP | basedpyright: `uv tool install basedpyright` (uv itself: `curl -LsSf https://astral.sh/uv/install.sh \| sh`) |
| Python debugging (dap-mode) | `debugpy` importable by the project interpreter (`uv add --dev debugpy`) |
| Per-project envs (envrc) | `direnv` (`sudo dnf install direnv`); optional — init guards on it |
| Julia LSP | JETLS (`jetls` in `~/.julia/bin`), Julia ≥ 1.12.2 |
| Julia formatting | Runic (`runic` in `~/.julia/bin`, `Pkg.Apps.add("Runic")`); JETLS shells out to it |
| R LSP | R `languageserver` package (needs `libuv-devel` to build its `fs` dep) |
| R formatting | `air` in `~/.local/bin` (posit-dev/air installer script) |
| Quarto render/preview | `quarto` CLI (editing `.qmd` works without it) |
| Mermaid render (mermaid-mode `C-c C-c`) | `mmdc` (`npm install -g @mermaid-js/mermaid-cli`); editing `.mmd` works without it |
| mu4e mail | Fedora `maildir-utils`, offlineimap, msmtp (see README) |
| forge / org-sync (GitHub) | GitHub token in `~/.authinfo.gpg` (`machine api.github.com login USER^forge password TOKEN`) and `git config --global github.user USER`; org-sync reads public repos without it |
| Spotify (smudge) | own Spotify OAuth app; client id/secret in `~/.keys/spotify-client-{id,secret}.txt` |
| Mode-line icons / font | JuliaMono Nerd Font Mono; `M-x nerd-icons-install-fonts` |
| Org from Git (build) | `make`, `makeinfo` (texinfo), network on first run |
| Org LaTeX previews | TeX Live (`latex`), `dvisvgm` with Ghostscript support (`dvisvgm --version=yes`); Emacs with SVG |
