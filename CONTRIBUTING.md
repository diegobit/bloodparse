# Contributing to bloodparse

Thanks for helping, and be kind to each other here. bloodparse is a port of [LiteParse](https://github.com/run-llama/liteparse) to Blood, and aims for the
same output, byte for byte. That decides most questions: LiteParse's behaviour is right, odd cases included, unless
[DIFFERENCES.md](DIFFERENCES.md) says otherwise.

## Report a problem
[Open an issue](https://github.com/doug-andrade/bloodparse/issues/new/choose) with the command, what you got and what you
expected. A small PDF that shows it helps most. **Issues are public, so never attach a private document**: make a page up
that has the same problem. Security problems go [through SECURITY.md](SECURITY.md) instead.

If LiteParse gives the same wrong result, please say so. It may be better reported there.

## Good things to work on
- A document that comes out differently than in LiteParse 2.26.0
- What [ROADMAP.md](ROADMAP.md) lists as left out or different
- Trying it on real scans and photos, or on a Mac with another macOS than 27, and telling what happened

For anything large, open an issue first, so that nobody works on it twice.

## Set up
You need Linux on x86-64, or a Mac with Apple Silicon, with Git, Python 3, Clang 16 or later, CMake and
[Rust](https://rustup.rs). On Ubuntu 24.04 that is `sudo apt-get install git python3 clang cmake curl g++`, and Rust. On a Mac
it is Apple's command line tools, CMake and Rust; [docs/usage.md](docs/usage.md#on-a-mac) has what can go wrong.

```sh
scripts/setup.sh                        # Blood, PDFium, Tesseract, resvg; a few minutes the first time
export PATH="$HOME/.blood/bin:$PATH"
sudo ldconfig "$PWD/vendor/lib"         # the tests load PDFium; not on a Mac
blood check && blood test
blood build -o ./bp
scripts/compare.py
```

**On a Mac, put `scripts/without_mac_fonts.sh` in front of `blood test` and every check.** The saved results were made without
its fonts, which change what PDFium measures, so most checks fail with them.

Everything downloaded goes to `vendor`, which Git ignores, and `~/.blood`.

Blood is young and changes often, so what you remember of it may be out of date. The guide of the pinned version is in
`~/.blood/toolchains/v0.0.26/share/skill/SKILL.md`, and `blood guide` lists more. Please don't change the version as part of
other work.

## Make a change
[ARCHITECTURE.md](ARCHITECTURE.md) says how a parse works and which file does what.
[CLAUDE.md](CLAUDE.md) is written for coding agents, but is the best guide for people too: what each check compares, what every
folder in `fixtures` holds, and the rules for PDFium's memory. The most important ones:

- **Port behaviour together with its tests.** A ported file starts with a comment that names its Rust source file.
- **Never edit `fixtures/expected` or other saved results of LiteParse to make a check pass.** They are the measure.
- **A result that differs from LiteParse on purpose** needs a line in [DIFFERENCES.md](DIFFERENCES.md), a test of its own, and
  the maintainer's agreement.
- **Never add LlamaIndex's model weights,** their settings, their lists of characters or anything made with them. Their licence
  isn't an open source one. The checks use made-up models.
- **Add only files that may be passed on.** For a new fixture, say in the pull request where it comes from. Make one up if you
  can. Code, data or fonts of others also need a line in [NOTICE](NOTICE).
- **Don't claim a speedup without a measured comparison.** `scripts/benchmark.py` has the way we measure.

## Before you send it
Run these, and say in the pull request which you ran:

```sh
blood check
blood lint        # look at what is new; a few warnings are known
blood test
blood build -o ./bp
for check in scripts/compare_*.py; do
  [ "$check" = scripts/compare_packages.py ] || "$check" || echo "FAILED: $check"    # that one needs a LiteParse build
done
scripts/compare.py
```

`.github/workflows/ci.yml` has the full list, with the checks of the Node, Python and WebAssembly packages. You need those only
if you changed what they use. After a change to a `package.blood` or to names that `program` or `wasm` uses, run
`scripts/test_blood_package.sh` too: only that finds what works here but not for a project that uses the library.

Keep a pull request to one subject, and add a line to [CHANGELOG.md](CHANGELOG.md) if a user would notice the change. You may
use AI tools; much of bloodparse was written with one. You answer for what you send, so read it and test it first.

## Licence
bloodparse is under [Apache-2.0](LICENSE). As section 5 of it says, what you send is under the same licence. There is no
other agreement to sign.
