// Only compiled: a program of TypeScript that imports the package.
import LiteParse, { searchItems, type ParseResult, type TextItem } from "bloodparse";

const parser = new LiteParse({ outputFormat: "markdown", poolSize: 2 });
const result: ParseResult = await parser.parse("document.pdf");
const found: TextItem[] = searchItems(result.pages[0].textItems, { phrase: "total" });
for await (const batch of parser.parseBatches(new Uint8Array(), { batchSize: 5 })) {
  const last: number = batch.endPage;
  console.log(last, found);
}
// @ts-expect-error an option that doesn't exist
new LiteParse({ wrong: true });
