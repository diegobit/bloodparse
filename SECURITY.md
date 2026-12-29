# Security

bloodparse is early software, on a language that isn't finished. Don't rely on it to protect anything yet.

## Report a problem
Please don't open a public issue. Use GitHub's private form:
**[Report a vulnerability](https://github.com/doug-andrade/bloodparse/security/advisories/new)**. Say what happens, with which
command and version (`git rev-parse HEAD`), and attach a file that shows it if you can.

This is a small project without a team on call, so there is no promised time for an answer. Only the newest `main` gets fixes.

## What counts
Please report, for example:
- a document that makes bloodparse run code, or read or write outside its own memory;
- a document or picture that shows, changes or sends other files of the computer. SVG files with `--svg-linked-pictures` may
  show pictures from other files: that is what the option is for;
- a password, a login or a page that ends up where it shouldn't, such as at another host than the OCR server you named;
- a download that is used without its checksum being right.

A flaw in PDFium, Tesseract, Leptonica, resvg, LibreOffice or Blood itself is best reported to that project. Tell us too if
bloodparse should change how it uses it. If LiteParse has the same flaw, it has
[a policy of its own](https://github.com/run-llama/liteparse/security/policy).

## What is known
These aren't secrets, so an ordinary issue is fine for them:
- **`https` to an OCR server relies on Blood's TLS package, which is unaudited.** So do the downloads of language data, whose
  checksums are checked. [docs/usage.md](docs/usage.md#with-a-server) says what to do instead.
- **A document can take very much time or memory, or end the program.** Some made-up SVG files do
  ([docs/usage.md](docs/usage.md#pictures)), and so do some PDFs. PDFium has no limit on how much a page may draw, so one of 2 KB
  can take all the memory, while its text is read, too. bloodparse's own reader has limits, but leaves pages over them to PDFium.
  Nothing of the document comes out then, and a batch of one job ends there.
- **Programs and libraries that you name are run as they are:** LibreOffice, ONNX Runtime and the models beside it.

## If you read files from strangers
Run bloodparse in a container or another sandbox, one document at a time, with limits on time, memory and disk, without
network access, and as a user that can read nothing else that matters.

On Linux, this sets a limit of 60 seconds and about 5 GB for one file:

```sh
(ulimit -v 5000000; timeout 60 ./bp parse file.pdf)
```

It exits with an error code if the file goes over one of them.
