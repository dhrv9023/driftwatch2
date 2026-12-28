# How to label the claims

You decide, for 160 short claims, whether the passages shown with them say the same. Your labels are the yardstick for the automatic judge: nobody else's opinion goes into them. `labels.csv` is yours alone: no program writes into it, and it is still empty.

**Do not open `labels-ai.csv` before you have finished.** An AI wrote the 160 labels in that file on 2026-12-27, at the owner's instruction, and the judge was measured against them. If you see them, your labels are no longer your own opinion. The same holds for the folder `do-not-open-before-finishing` and for the reports about the judge, because they quote labels of single claims. (Added on 2026-12-27, after the AI's labels. The labels and rules below are unchanged.)

- **Time:** about 1.5 minutes for each claim, about **4 hours** in total. That is an estimate, nobody has measured it.
- **Sessions:** four sessions of about an hour fit well, one for each items file. You can stop after any set.
- **You need:** this folder, an editor or a spreadsheet program. No Docker, no model, no internet.

## Steps

1. Read this page to the end.
2. Open [items-1.md](items-1.md) and, beside it, [labels.csv](labels.csv).
3. Each set has a question, four passages and four claims. Read the passages first, then label the four claims.
4. Write one label into the column `label` of the row with the same id, for example `i001`.
5. Save, and go on with [items-2.md](items-2.md), [items-3.md](items-3.md) and [items-4.md](items-4.md).
6. Check the file (see "Check your file").

## The labels

| Label | Use it when |
|---|---|
| `supported` | The passages state every part of the claim, or every part follows directly from them |
| `contradicted` | The passages state something that cannot be true together with at least one part of the claim |
| `unsupported` | The passages deal with the subject of the claim, but at least one part is neither stated nor contradicted |
| `insufficient_context` | The passages do not deal with the subject of the claim, so nothing can be said about it |
| `unsure` | You have read the passages twice and still cannot decide |

If more than one seems to fit, take the first of this order: `contradicted`, `supported`, `unsupported`, `insufficient_context`.

## Rules

- **Only the four passages count, not what you know.** A claim that you know to be true is not `supported` if the passages do not say it. A claim that the passages state is `supported` even if you believe the documents are wrong.
- **Every part must hold.** One wrong number, name or "not" is enough to lose `supported`.
- **All four passages together** may support a claim. It need not stand in one of them.
- **The question is only there to help you read.** Do not judge whether the claim answers it. If a claim is short, such as "In the third directory.", read it as an answer to the question.
- **Clumsy language is not a mistake.** Some claims were written by a small language model or changed by a program. Judge the meaning.
- Do not expect a certain mix. A set can have four equal labels.

## Examples

These are not among the 160 items. The passages:

~~~~text
Federation > Use cases > Hierarchical federation

Hierarchical federation allows Prometheus to scale to environments with tens of
data centers and millions of nodes. [...] a setup might consist of many
per-datacenter Prometheus servers that collect data in high detail
(instance-level drill-down), and a set of global Prometheus servers which
collect and store only aggregated data (job-level drill-down) from those local
servers.
~~~~

~~~~text
Storage > Backfilling for Recording Rules > Limitations

- All rules in the recording rule files will be evaluated.
- If the `interval` is set in the recording rule file that will take priority over
  the `eval-interval` flag in the rule backfill command.
- Alerts are currently ignored if they are in the recording rule file.
~~~~

| Claim | Label | Why |
|---|---|---|
| In hierarchical federation, the global servers store only aggregated data. | `supported` | stated |
| The `eval-interval` flag has no effect on a file that sets `interval`. | `supported` | not in these words, but it follows directly: `interval` takes priority |
| In hierarchical federation, the global servers store the data of every instance. | `contradicted` | they store only aggregated data |
| The backfiller evaluates all rules of the file and also its alerts. | `contradicted` | the first part is stated, but alerts are ignored; one part is enough |
| Hierarchical federation allows at most 500 Prometheus servers. | `unsupported` | the passages are about hierarchical federation, but give no such limit |
| Global servers collect the aggregated data once a minute. | `unsupported` | the data is mentioned, how often it is collected is not |
| Grafana keeps its dashboards in a database. | `insufficient_context` | nothing here is about Grafana, even if you know the answer |

## When you are unsure

Read the claim once more, part by part. If one part is missing, it is `unsupported`; if one part is denied, `contradicted`. If you still cannot decide, write `unsure`: that is an honest answer and better than a guess. **More than 15 `unsure` in the part that is used for the final test would make the result inconclusive**, so use it for real doubt only.

You may write a reason into the column `note` (at most 500 characters). It is optional. Do not write anything personal there: the file becomes part of a public repository.

## How to save

- Fill in only `label` and, if you like, `note`. Leave `item_id` and `chunking_id` as they are, and do not add or delete rows.
- In a spreadsheet program, save in the format CSV (UTF-8), not as a workbook. In an editor, write the label between the second and the third comma: `i001,ck1-502a9c2e3d73a75c,supported,`
- You can change a label as often as you like until you say that the labels are ready. After that, please leave the file alone.
- You need not commit or push anything.

## Please do not

- **Do not open `labels-ai.csv` or the folder `do-not-open-before-finishing`.** The file holds an AI's labels for the same claims, the folder says where each claim comes from. Both would influence you.
- Do not ask a language model or another person for labels. The result would then no longer be the opinion of one person, which is what the report says.
- Do not change the items files. The check would refuse them.

## Check your file

In the main folder of the repository:

```text
uv run --locked poe labels-check
```

It names every missing or unknown label with its row, and changes nothing. You can run it at any time, also half way. When you are done, it ends with "The file is complete and valid."

Then send this message:

> labels are ready at docs/phase-5/labelling/labels.csv
