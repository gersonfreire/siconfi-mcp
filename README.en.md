# SICONFI — my city finances

<!-- mcp-name: io.github.gersonfreire/siconfi-mcp -->

[![PyPI](https://img.shields.io/pypi/v/siconfi-mcp)](https://pypi.org/project/siconfi-mcp/) [![Downloads](https://img.shields.io/pypi/dm/siconfi-mcp)](https://pypi.org/project/siconfi-mcp/) [![GitHub stars](https://img.shields.io/github/stars/gersonfreire/siconfi-mcp)](https://github.com/gersonfreire/siconfi-mcp) [![MIT license](https://img.shields.io/github/license/gersonfreire/siconfi-mcp)](LICENSE)

**Ask your assistant how much your city hall collected, spent on health and
education, and whether it is close to Brazil's Fiscal Responsibility Law
limits — with source, period and the entity's IBGE code.**

An MCP (Model Context Protocol) server in Python for the open-data API of
SICONFI (Brazil's public-sector accounting and fiscal information system),
run by the National Treasury Secretariat. The point is not wrapping annexes:
it is the citizen interpretation layer — per capita figures, comparisons
between similar-sized cities, plain-language translation of accounting jargon
(RREO, RGF, DCA, restos a pagar, RCL) and declared provenance in every answer.

**No key, no sign-up, no cost:** the SICONFI open-data API requires no
identification, and the server asks for no credentials. In the optional
HTTP mode, whoever operates the server may require a token from callers —
that protects the server, it is not sign-up with the source.

> **Independent, unofficial project.** Not affiliated with the National
> Treasury Secretariat. It only uses SICONFI's public open-data API.

## ⭐ If you download or use it, leave a star

If this project is useful to you, **star the repository on GitHub**:
<https://github.com/gersonfreire/siconfi-mcp>

It is quick, free, and helps other people find the project — and the
maintainer know it is being used.

## Support the maintenance on Patreon

Anyone who wants to support the maintenance with a monthly amount can do so
on Patreon: <https://www.patreon.com/gersonamorim>. Support is voluntary and
no feature depends on it: the server stays free and complete for everyone,
and the star above remains the immediate way to help.

## Project status and validation

**Published version 0.17.0 (2027-01-01)**, with twenty-two tools;
on `main`, not yet published, `para_onde_foi_cada_real` (issue #20),
the twenty-third tool (twenty-three in total), plus the hosted
read-only demonstration mode (issue #17), code ready and nothing
hosted yet: the eight initial MVP tools (0.1.0) plus
`comparar_cidades` (0.2.0), `dependencia_transferencias` (0.3.0),
`ranking_municipios_uf` (0.4.0), `dinheiro_federal_na_cidade` (0.5.0),
`cidades_do_mesmo_porte` (0.7.0), `projecao_fechamento_exercicio`
(issue #9) and `credibilidade_do_orcamento` (issue #10), from 0.9.0, and
`cartao_do_cidadao` (issue #11), from 0.10.0, and
`para_onde_foi_meu_iptu` (issue #12), from 0.11.0, and
`pauta_audiencia_publica` (issue #13), from 0.12.0, and
`o_que_mudou_no_bimestre` (issue #14), from 0.13.0, and
`simulador_orcamento_cidadao` (issue #15), from 0.14.0, and
`de_onde_vem_cada_real` (issue #19), from 0.16.0, and
`custo_da_camara_cidade` (issue #16) and the city visual panel
(MCP App, issue #18), from 0.17.0, with protected
HTTP and the client tests from 0.6.0, Patreon support from 0.6.1 and
OAuth 2.1 authentication for hosted HTTP from 0.8.0. The citizen card
was checked against the real API on 2026-12-29 (Vitória/ES, 2025/6th
bimester, and Serra da Saudade/MG), as was the IPTU calculator
(informed amount and declared per-inhabitant average, same entities
and period); the public-hearing agenda was checked against the real
API on 2026-12-30 (Vitória/ES, 2025/6th bimester).
`o_que_mudou_no_bimestre` (issue #14), from 0.13.0, is the nineteenth
tool: a citable bimonthly fiscal timeline, covered by offline tests;
checking it against the real API is still pending.
`simulador_orcamento_cidadao` (issue #15), from 0.14.0, is the
twentieth tool — a hypothetical simulation of moving percentage
points between areas within the Annex 14 minimums, covered by
offline tests; checking it against the real API is still pending.
Version 0.15.0 added no new tool: it brought the read-only
demonstration mode (issue #17) to HTTP mode, with rate limits and
caps on requests, source calls and declared monthly cost — code
ready, no demonstration endpoint hosted yet and no provider
contracted (details in
[docs/demonstracao-hospedada.md](docs/demonstracao-hospedada.md),
in Portuguese). `de_onde_vem_cada_real` (issue #19), from
0.16.0, is the twenty-first tool: of
each R$ 100 of revenue except intra-budgetary items in the filed
bimester, how much is own revenue and how much is transfers, per
inhabitant, with a 12-month detail on a separate basis, evolution
in the same bimester, the median of similar-sized cities with no
ranking and a card of up to 700 characters; covered by offline
tests and checked against the real API on 2027-01-01
(Vitória/ES and Serra da Saudade/MG, 2026/5th bimester, without
peers; on the simplified report, omitted groups refuse the slice
and the residual is declared).
`custo_da_camara_cidade` (issue #16), from 0.17.0, is the
twenty-second tool — liquidated Legislative-function spending
per inhabitant and as a share of liquidated spending in the filed
bimester, with subfunctions, evolution by bimester/year and the
median of similar-sized cities with no ranking, checked against
the real API on 2027-01-01 (Vitória/ES and Serra da Saudade/MG,
2026/5th bimester) — and the city visual panel (MCP App, issue
#18), from 0.17.0, for the citizen card, what changed in the
bimester and how much the council costs, with a complete text fallback and not yet
proven in a real MCP Apps client. `para_onde_foi_cada_real`
(issue #20), on `main` and not yet published, is the twenty-third
tool: of each R$ 100 of liquidated spending except intra-budgetary
items in the filed bimester, how much went to payroll, running
costs, investment and debt, per inhabitant, with evolution in the
same bimester, the median of similar-sized cities with no ranking
and a card of up to 700 characters; covered by offline tests and
checked against the real API on 2027-01-02 (Vitória/ES and Serra
da Saudade/MG, 2025/6th bimester, and Vitória with 5 peers).
The source-validation spike was completed on 2026-12-25 with real keyless queries: endpoints,
annex-to-question mapping, population for per capita figures, rectification
and missing-delivery behaviour are documented in
[docs/validacao-fonte-siconfi.md](docs/validacao-fonte-siconfi.md)
(Portuguese). The tools are implemented and the eight initial ones checked against
the real API (Vitória/ES and Serra da Saudade/MG, Brazil's smallest
municipality, on the simplified report), with offline tests. The generic
package shared with the sibling projects is wired: Markdown/CSV `formato`
with the source inside the content and partiality flagged, a star request
in the response (once per session, on the fifth successful response;
`SICONFI_PEDIDO_ESTRELA=0` disables it), structured `cruzamento_sugerido`
by IBGE code and twelve prompts (roteiros; the fifth, for the citizen card, from 0.10.0, the sixth, for the IPTU calculator, from 0.11.0, the seventh, for the public-hearing agenda, from 0.12.0, the eighth, for what changed in the bimester, from 0.13.0, the ninth, for the budget simulator, from 0.14.0, the tenth, for where each real comes from, from 0.16.0, the eleventh, for how much the council costs, from 0.17.0, and the twelfth, for where each real went, on `main`). Patreon support is linked to the
repository through `.github/FUNDING.yml` (`patreon: gersonamorim`),
released in 0.6.1, with GitHub Sponsorships already enabled. OAuth
authentication for hosted HTTP (resource server, issue #8),
released in 0.8.0: it validates JWT access tokens from an
external provider, with no accounts and no charging — no tool is
paid or exclusive, and local/stdio mode remains free and complete
([ROADMAP.md](ROADMAP.md)). It has not been tested against a real
provider or in an MCP client running the full flow yet.
- **Protected HTTP**, released in 0.6.0:
  optional `streamable-http` transport via `MCP_TRANSPORT=http` or
  `--transporte http`, with per-user tokens, a shared token and/or a
  secret path, a `/health` route and declared limits, covered by
  offline tests (`tests/test_http.py`). It has not been tested in a
  full conversation inside a real HTTP client yet; stdio remains the
  default.
- **`cidades_do_mesmo_porte`, released in 0.7.0**
  (issue #6): automatic peers of similar population — same state by
  default, region or Brazil, default band of 0.5× to 2× the population
  from the official entity list (declared fiscal year), with caps on
  peers and attempts — in the same fiscal year and bimester, with the
  city's position against the peers' median and quartiles for revenue,
  spending and health/education per inhabitant, transfer dependence
  and LRF limits when comparable; declared denominator, exclusions
  named with reasons and no merit ranking. Checked against the real
  API on 2026-12-27 (Vitória/ES and Serra da Saudade/MG; recorded in
  [docs/validacao-fonte-siconfi.md](docs/validacao-fonte-siconfi.md),
  Portuguese). It is the package's thirteenth tool.
- **Clients tested on 2026-12-26** (details under
  "Install and clients" below): Codex recognized the published
  configuration and Cursor started the published server and listed
  the 12 tools; a real query was checked over the MCP protocol with
  the same command from the configuration. A full model conversation,
  in any client, has not been verified yet, and VS Code remains
  untested.

- **Proven:** the API answers without identification; totals match across
  annexes to the cent in the tested cases; entity population comes in the
  response itself; LRF limits come pre-computed in the RGF; the delivery
  extract distinguishes delivery, rectification and absence.
- **Recorded traps:** small municipalities file a simplified report (semiannual
  RGF); an empty HTTP 200 is ambiguous and is never interpreted without the
  delivery extract; Annexes 08 and 12 do not exist in the API — education and
  health minimums only appear in Annex 14; population shifts between fiscal
  years (census effect) and long per-capita series must flag the break.
- **Not yet proven:** exact legal deadline per report/branch, behaviour under
  heavy use, years before 2023, and name/package availability on PyPI and the
  MCP registry.

## Questions the MVP answers

1. “How much did my city hall collect and spend this year? Surplus or deficit?”
2. “How much does the city spend on health and education per inhabitant?”
3. “Is city hall close to the personnel-spending limit of the Fiscal
   Responsibility Law?”
4. “How much revenue is its own (property and service taxes) and how much
   comes from transfers? Does the city depend on the federal government?”
5. “Did the city file its fiscal reports on time?”
6. “Does my city spend more or less than similar-sized neighbours?”
7. “Is the city's debt growing?”
8. “How much was committed, liquidated and paid — and how much was left in
   restos a pagar (carry-over payables)?”
9. “How much federal money did my city declare receiving — and does it
   match what the Portal da Transparência shows?”
10. “Give me my city's budget in plain language, as a card I can share?”
11. “Where did my IPTU (property tax) go?” (estimated calculator: the
    bill amount split in the same proportion as the city's spending,
    by area and by type)
12. “What questions do I take to my city's public hearing?” (agenda
    with up to five questions carrying evidence, a fair comparison,
    source and the document to request, with no accusation)
13. “What changed in my city's accounts this bimester?” (a citable
    fiscal timeline against the previous bimester and the same
    bimester last year, with filings, delays and rectifications from
    the delivery extract and a social-control routine)
14. “What if the city prioritised another area?” (a hypothetical
    simulator moving percentage points between functions, within
    the legal Annex 14 minimums, with a reasoned refusal when the
    hypothesis breaks a minimum)
15. “Where does each real of my city come from?” (of each R$ 100
    of revenue, how much is its own and how much is transfers,
    with evolution, the median of similar-sized cities and a
    short card)
16. “How much does my city's council cost?” (Legislative function
    per inhabitant and as a share of spending, with evolution, the
    median of similar-sized cities and a short card)
17. “Where did each real of my city go?” (of each R$ 100 of
    liquidated spending, how much is payroll, running costs,
    investment and debt, with evolution, the median of
    similar-sized cities and a short card)

## Tools

Twenty-two published tools in 0.17.0 plus the twenty-third,
`para_onde_foi_cada_real` (issue #20), on `main` and not yet
published, added to the twenty-second,
`custo_da_camara_cidade` (issue #16), and the city visual panel
(MCP App, issue #18), from 0.17.0, on the citizen
card, what changed in the bimester and the council cost (the
read-only demonstration mode, issue #17, from 0.15.0, is not a
new tool)
(the eight MVP tools plus `comparar_cidades`, from
0.2.0, `dependencia_transferencias`, from 0.3.0,
`ranking_municipios_uf`, from 0.4.0, `dinheiro_federal_na_cidade`,
from 0.5.0, `cidades_do_mesmo_porte`, from 0.7.0,
`projecao_fechamento_exercicio` and `credibilidade_do_orcamento`, from
0.9.0, `cartao_do_cidadao`, issue #11, from 0.10.0, and
`para_onde_foi_meu_iptu`, issue #12, from 0.11.0, and
`pauta_audiencia_publica`, issue #13, from 0.12.0, and
`o_que_mudou_no_bimestre`, issue #14, from 0.13.0, and
`simulador_orcamento_cidadao`, issue #15, from 0.14.0, and
`de_onde_vem_cada_real`, issue #19, from 0.16.0, and
`custo_da_camara_cidade`, issue #16, from 0.17.0, and
`para_onde_foi_cada_real`, issue #20, on `main`),
following the
sibling projects' conventions: a `fonte` (source) block in every response including errors, Markdown/CSV `formato`, declared
partial failure, declared period and population, rich descriptions with a
tested cap.

| Tool | Answers | Status |
|---|---|---|
| `buscar_ente` | Municipality/state name → IBGE code, sphere, population; ambiguous names return candidates | available |
| `panorama_fiscal` | Revenue, spending by stage, result, carry-over payables, largest functions | available |
| `receitas_do_ente` | Own revenue vs transfers, with each group's share | available |
| `despesas_por_funcao` | Health, education and other functions in value, share and per inhabitant | available |
| `limites_lrf` | Personnel and debt over net current revenue vs LRF limits, with alert bands | available |
| `entregas_e_prazos` | RREO, RGF and DCA filings, delays and rectifications | available |
| `historico_fiscal` | Series by fiscal year/period, nominal values declared as nominal | available |
| `comparar_cidades` | Two to five cities in the same fiscal year and bimester: revenue, function spending per inhabitant, LRF limits and filings, no ranking; percentage differences only when the cuts are comparable | available |
| `dependencia_transferencias` | How much revenue comes from transfers (current and capital) and how much is own revenue, with origin (Union, states) and a 12-month detail of FPM, ICMS, IPVA and FUNDEB against IPTU, ISS, ITBI and IRRF; percentages only on a comparable cut, refused with a reason otherwise | available |
| `ranking_municipios_uf` | Ranking of a state's municipalities on one indicator (revenue, liquidated spending, health or education per inhabitant, or transfer dependence), same fiscal year and bimester, with a declared denominator — included out of how many municipalities —, exclusions with reasons and a highlighted city | available |
| `dinheiro_federal_na_cidade` | Federal money the entity declares receiving (current transfers from the Union), share of revenue and per inhabitant, 12-month FPM on a separate basis and an optional confrontation with a Portal da Transparência value supplied by the caller; a difference only on comparable cuts, refused with reasons and no difference field otherwise | available |
| `cidades_do_mesmo_porte` | Automatic peers of similar population (same state by default, region or Brazil; declared band and caps) in the same fiscal year and bimester, and the city's position against the peers' median and quartiles for per-capita figures, transfer dependence and comparable LRF limits; declared denominator, exclusions with reasons, no merit ranking | available |
| `projecao_fechamento_exercicio` | Early warning: three statistical scenarios (conservative, central, optimistic) for closing the fiscal year from the filed bimester — revenue, spending by stage, result, carry-over payables, personnel/net revenue against the LRF limit and education/health minimums, with declared assumptions and formula; not an official forecast, insufficient base refuses the scenario with a reason | available |
| `credibilidade_do_orcamento` | Does the approved budget (LOA) match reality? Signed error of forecast revenue and fixed spending against actuals, by closed fiscal year and by function, initial and updated bases always separate, net additional credits, chronically under/overestimated functions and same-size peers with no ranking | available |
| `cartao_do_cidadao` | Citizen card: the budget in plain language in a single answer — revenue collected, health and education per inhabitant, education/FUNDEB/health minimums from Annex 14 and the median of similar-sized cities in the same bimester, with source, denominators and a short shareable card, plus Markdown/CSV; no management ranking, missing data never becomes zero | available |
| `para_onde_foi_meu_iptu` | Where did my IPTU go: estimated calculator that splits the informed bill amount — or, with no amount, the declared per-inhabitant average of the 12-month net IPTU (Annex 03; per inhabitant, not per property) — in the same proportion as the fiscal year/bimester's liquidated spending, in two readings that are never added together: by area (health, education, special charges including debt, other areas; Annex 02) and by type (personnel, debt as interest plus amortization, other spending; Annex 01), with method, explicit fiscal year/source and a shareable text, plus Markdown/CSV; declared estimate, not tracking, missing data never becomes zero | available |
| `pauta_audiencia_publica` | Public-hearing agenda: up to five questions to read at a hearing, council session or board meeting, selected by declared thresholds from filings/deadlines, education/FUNDEB/health minimums from Annex 14, LRF limits, transfer dependence, health/education per inhabitant against the median of similar-sized cities, closing projection and budget credibility — each with numeric evidence, a fair comparison only when comparable (size, period and denominator; without comparability, no difference field), source, fiscal year/period, the self-declared data limit and the document to request, plus a full Markdown agenda, a shareable card and an evidence CSV; no question asserts wrongdoing, missing data becomes a transparency/deadline question and never zero, and with no relevant signal the agenda comes back empty and declared | available |
| `o_que_mudou_no_bimestre` | What changed in the bimester: a citable fiscal timeline of the filed bimester against the previous one and the same bimester last year — accumulated revenue and spending, spending by function, health/education per inhabitant, minimums only from Annex 14, LRF limits from the most recent RGF closed by the bimester's end, and filing/delay (declared reference deadline)/rectification events from the delivery extract, with the largest variations carrying explicit base and denominator (percentage omitted on a zero, negative or non-comparable base; in the 1st bimester, a two-month accumulation against last year's closing is refused), the median of similar-sized cities only in the current bimester (call cost declared; `incluir_pares=false` skips that collection), a Markdown timeline, a shareable card with the self-declared source and showcase/project links, a variations CSV and a bimonthly social-control routine linked to the public-hearing agenda; missing data never becomes zero or “no change”, an intermediate-bimester minimum is not the year-end closing, and a variation is a fact to ask about, never a claim of wrongdoing | available |
| `simulador_orcamento_cidadao` | Citizen budget simulator: move percentage points between areas (e.g. `["Saúde:+2", "Urbanismo:-2"]`, summing to zero) over the filed bimester's liquidated spending except intra-budgetary items (RREO Annex 02, delivery extract deciding; base, period and population declared), with an envelope in reais and per inhabitant and a constant total; education/health minimums only from Annex 14, with the effect estimated on the annex's implicit base under the declared assumption that each real moved in the function counts in full toward the minimum — a hypothesis that closes the fiscal year below the minimum is refused with a reason, with no dressed-up number, and an intermediate bimester is monitoring with an estimated compensation; FUNDEB is not verifiable from the function; LRF limits from the most recent RGF Annex 06 closed by the bimester's end, with a declared indeterminate effect; a non-comparable base refuses with no number in its place, missing data never becomes zero; shareable card labelled as a hypothetical simulation over self-declared data, public-hearing routine, movements CSV and Markdown/CSV export; not an official proposal, revenue forecast or management/vote recommendation | available |
| `de_onde_vem_cada_real` | Where does each real of my city come from: of each R$ 100 of revenue except intra-budgetary items in the filed bimester (RREO Annex 01, delivery extract deciding; declared denominator and formula), how much is own revenue and other current revenue, current transfers, capital transfers and other capital revenue, with no double counting and the residual to close 100 declared ownerless when a group is missing or divergent, in absolute value and per inhabitant (population from the report itself); origin of current transfers and a 12-month detail of IPTU, ISS, ITBI and IRRF against FPM, ICMS, IPVA and FUNDEB (Annex 03, separate basis; FUNDEB is mixed-origin and tied to education, and health transfers are not detailed in the proven lines), evolution in the same bimester of previous fiscal years in percentage points with population breaks flagged, and the median of similar-sized cities with no ranking, a shareable card of up to 700 characters, public-hearing questions, a slices CSV and Markdown/CSV export; missing data never becomes zero and transfer dependence is structural, not an accusation | available |
| `custo_da_camara_cidade` | How much does my city's council cost: liquidated Legislative-function spending in the filed bimester (RREO Annex 02, delivery extract deciding) per inhabitant (population from the report itself) and as a share of liquidated spending except intra-budgetary items on the same cut, with subfunctions and no double counting, evolution across the fiscal year's bimesters and in the same bimester of previous fiscal years in nominal values with population breaks flagged, and the median of similar-sized cities with no ranking, a shareable card of up to 700 characters, public-hearing/council questions, an evolution CSV, Markdown/CSV export and a visual panel in MCP Apps clients; missing data never becomes zero, no individual councillor salary, no judgement of excessive spending and no comparison with a constitutional cap the source does not support | available |
| `para_onde_foi_cada_real` | Where did each real of my city go: of each R$ 100 of liquidated spending except intra-budgetary items in the filed bimester (RREO Annex 01, delivery extract deciding; denominator and formula declared), how much went to payroll, running costs, investment and debt (interest and amortisation), with no double counting and the residual to close 100 declared with no owner when an account is missing or the source diverges, in absolute value and per inhabitant (population from the report itself); unrecorded financial investments (inversões) are declared and only count when declared, with cross-checks against current and capital spending in the same annex, evolution in the same bimester of previous fiscal years in percentage points with population breaks flagged and the median of similar-sized cities with no ranking (payroll and investment), a shareable card of up to 700 characters, public-hearing questions, a slices CSV and Markdown/CSV export; missing data never becomes zero, Annex 01 payroll is not the LRF personnel spending, running costs are not waste and liquidated investment is not a delivered work | on `main`, next release |
| `cobertura_e_metodologia` | What the source covers, freshness, honest limits and official link | **available** |

## Honest limits

- **Self-declared data.** SICONFI receives what the city or state declares; it
  is not an audit. Cross-annex divergences are shown as they are, with an
  alert — never silently corrected or treated as proof of wrongdoing.
- **Delays, absences and rectifications.** An entity that has not filed shows
  as “not filed as of the query date”, never as zero. Rectification changes
  the number: the response declares the filing date used.
- **Unfair comparisons.** Absolute values across very different city sizes
  mislead; every comparison declares size, population year and period.
  Rankings ship only with a declared denominator and coverage (included out
  of how many municipalities, exclusions with reasons) and are refused with
  fewer than two comparable municipalities; high per-capita figures in small
  municipalities reflect revenue sharing and fixed costs, not quality.
- **Jargon that becomes a wrong headline.** Committed ≠ liquidated ≠ paid;
  budgeted revenue ≠ collected revenue; carry-over payables are not “hidden
  debt”; an execution surplus is not profit. No alert uses accusatory language.
- **Low freshness.** RREO is bimonthly, RGF quarterly (semiannual when
  simplified), DCA annual. The current year is execution in progress and is
  marked as such; bimonthly data is never presented as “now”.
- **Cross-source confrontation.** Constitutional transfers, agreements
  (convênios) and amendments (emendas) are different things, and direct
  federal spending in the territory never passes through the entity's
  budget. Confronting a Portal da Transparência value only computes a
  difference on comparable cuts (same nature, destination, stage and
  accumulated period); otherwise it returns `comparavel: false` with
  reasons and no difference field. No server calls another.
- **Nominal values.** Historical series in current reais overstate growth;
  correcting requires a declared index and base year.
- **Bimonthly timeline.** RREO values accumulate from January to the
  bimester: against the previous bimester what matters is the two-month
  increment (same fiscal year); against the same bimester last year,
  same-size accumulations in nominal values. In the 1st bimester there
  is no comparison against last year's closing. A small base inflates
  percentages — the base is always explicit — and a variation is a fact
  to ask about, never a claim of wrongdoing.

## Where this project is listed

- **Project page:** https://gersonfreire.github.io/ — showcase of the four open-data MCP servers
- **Official MCP server registry:** `io.github.gersonfreire/siconfi-mcp` (current published version)
- **Glama:** grade A in the directory's evaluation — https://glama.ai/mcp/servers/gersonfreire/siconfi-mcp
- **LightNow:** https://lightnow.ai/servers/io.github.gersonfreire/siconfi-mcp

Downloads and clones include automation from directories and installers;
they are not a user count.


## Sibling projects

This project is part of a set of four MCP connectors for Brazilian public
data, by the same maintainer, citing one another and using the **municipality
IBGE code** as the common cross-reference key:

| Project | Answers |
|---|---|
| **[Portal da Transparência](https://github.com/gersonfreire/mcp-portal-transparencia)** | How much the federal government paid, to whom, and how much it sent to my city (CGU) |
| **SICONFI — my city finances** (this one) | How much my city/state collected and spent in total, and whether it is within the limits (National Treasury) |
| **[Preço na Bomba](https://github.com/gersonfreire/preco-na-bomba-mcp)** | What it costs to live in the city: fuel and LPG by station (ANP) |
| **[Escola da Minha Cidade](https://github.com/gersonfreire/escola-da-minha-cidade-mcp)** | Schools, IDEB and infrastructure of my city's school network (INEP) |

With the connectors installed side by side, questions none of them answers
alone become answerable:

- “The amendment that reached my city turned into spending on what?”
  (Portal + SICONFI)
- “Of everything my city hall spent, how much came from the federal
  government?” (Portal + SICONFI)
- “How much does city hall spend per inhabitant on education — and how is the
  network's IDEB?” (SICONFI + Escola da Minha Cidade)
- “Per-inhabitant spending rose — and the LPG cylinder, over the same period?”
  (SICONFI + Preço na Bomba, cost-of-living context, no implied causality)

No server calls another: responses carrying an entity include a
`cruzamento_sugerido` block with ready identifiers, and the assistant does the
cross-referencing with the connectors installed.

## Install and clients

```bash
uvx siconfi-mcp
```

Or with Docker (stdio, run with `-i`):

```bash
docker run -i --rm ghcr.io/gersonfreire/siconfi-mcp:latest
```

Stdio is the default transport and there is no key or sign-up: the
first run downloads the package from PyPI. Protected HTTP is opt-in
(section below). Typical MCP client configuration:

```json
{
  "mcpServers": {
    "siconfi": {
      "command": "uvx",
      "args": ["siconfi-mcp"]
    }
  }
}
```

### Compatibility

Clients actually tested by the project, with the published 0.5.0
version via `uvx`:

| Client | Transport | Version and test date | What was proven | Known limitations |
|---|---|---|---|---|
| Codex | stdio | codex-cli 0.164.0-alpha.9, 2026-12-26 | Recognized the `config.toml` configuration below (`codex mcp list`/`get`, server enabled) | No authenticated model session: a full conversation was not verified (see below) |
| Cursor | stdio | Cursor CLI 2026.12.23-045d656, 2026-12-26 | Started the server from the configuration below and listed the 12 tools (`cursor-agent mcp list-tools`), even without login | Full model conversation not verified; the first run downloads the package from PyPI |

The real query was checked on 2026-12-26 over the MCP protocol, with
the same command and arguments as the configurations below: the server
(version 0.5.0, via `uvx`) listed the 12 tools and 4 prompts and
answered `buscar_ente` for Vitória/ES — IBGE code 3205309, with the
`fonte` (source) block. That proves the server and the configuration;
it does not prove the conversation inside a client, which depends on
each client's authenticated session.

VS Code has a ready configuration below, following the portable
`mcpServers` format, but has **not been tested** yet — without a
logged-in session in this environment, it did not start the server —
so it is not in the table. If you use a client outside the table,
report the result in the issues: that is how a client enters it, with
a real version and date.

**Codex (stdio, tested).** In `~/.codex/config.toml`:

```toml
[mcp_servers.siconfi]
command = "uvx"
args = ["siconfi-mcp"]
```

**Cursor (stdio, tested).** In `~/.cursor/mcp.json` (all projects) or
`.cursor/mcp.json` (one project):

```json
{
  "mcpServers": {
    "siconfi": {
      "command": "uvx",
      "args": ["siconfi-mcp"]
    }
  }
}
```

**VS Code (stdio, not tested).** Current VS Code reads the portable
`mcpServers` format from `~/.copilot/mcp-config.json` (all workspaces)
or `.mcp.json` at the project root (shareable with the team):

```json
{
  "mcpServers": {
    "siconfi": {
      "type": "stdio",
      "command": "uvx",
      "args": ["siconfi-mcp"]
    }
  }
}
```


## Protected HTTP mode (optional)

Stdio remains the default for local clients. To expose the connector
to other people — for example a custom connector speaking
`streamable-http` — run the same server over HTTP:

```bash
MCP_TRANSPORT=http siconfi-mcp
# equivalent: siconfi-mcp --transporte http
```

By default it listens only on `127.0.0.1:8000`, with the MCP endpoint
at `/mcp` and an open `GET /health` route (status and version only —
never a credential, and it does not query the source). All tools
answer exactly as over stdio, querying the public API live; the
query cache belongs to the process and is shared among callers.

**Protection.** Outside the local machine (`MCP_HOST` other than
`127.0.0.1`), the server **refuses to start** without one of these
protections, unless explicitly waived
(`MCP_PERMITIR_SEM_AUTENTICACAO=1`, for operators who already protect
it another way, such as OAuth in a proxy or a private network):

- `MCP_TOKENS_POR_USUARIO`: one token per person, as
  `name=token,other=token`, required as
  `Authorization: Bearer <token>`. Each name identifies the caller
  inside the process (the star-request count is per person) and
  revoking someone means removing their entry and restarting, without
  changing anyone else's token. At most 100 named tokens.
- `MCP_TOKEN`: one shared token, also as
  `Authorization: Bearer <token>`, for clients that allow custom
  headers. No per-person identity.
- `MCP_SEGREDO_URL`: secret path; the endpoint becomes
  `/mcp/<secret>`, for clients that cannot send their own
  authentication header. Treat the full URL as a password. Also no
  per-person identity.
- **OAuth 2.1** (`MCP_OAUTH_ISSUER` + `MCP_OAUTH_AUDIENCE`): this
  server as a *resource server*, validating JWT access tokens from an
  external provider (signature against its JWKS, issuer, audience,
  expiry and optional `MCP_OAUTH_ESCOPOS` scopes), with discovery at
  `/.well-known/oauth-protected-resource` (RFC 9728) pointed to by the
  401 challenge. Requires the optional dependency
  (`pip install "siconfi-mcp[oauth]"`); `MCP_OAUTH_JWKS_URL` is
  optional (otherwise discovered via the issuer's OIDC document).
  There is no authorization server, accounts or charging here: the
  provider is the operator's, no tool is paid or exclusive, and local
  stdio remains free and complete, with no OAuth at all. Not yet
  tested against a real provider or in an MCP client running the full
  flow — validation is covered by offline tests (`tests/test_oauth.py`).

Token and secret path can be combined; then both are required. Each
value must be at least 16 characters, but for public use generate at
least 32 random bytes —
`python -c "import secrets; print(secrets.token_urlsafe(32))"` —
shorter values warn at startup. With a secret path, the process access
log is turned off so the secret does not land in logs.

**Declared limits:** at most 1,000 HTTP sessions, 30 minutes of
session idle time, MCP request bodies up to 4 MiB and 100 named
tokens. Outside the demonstration mode below, there is no rate limit,
no per-person quota and no built-in authorization server: whoever
exposes the server publicly terminates HTTPS in a
trusted proxy, applies rate limiting and alerts there, and sets
`MCP_ALLOWED_HOSTS` to the public domain (Host/Origin validation
against DNS rebinding). Mind the caller's cost:
`ranking_municipios_uf` on a large state makes hundreds of queries to
the Treasury API the first time; `o_que_mudou_no_bimestre` without
peers reads three years of delivery extract and up to 12 annexes, and
with peers (the default) adds the same-size peer collection in the
current bimester (`incluir_pares=false` skips it). Details and the incident-response
plan are in [docs/seguranca-http.md](docs/seguranca-http.md) (in
Portuguese).

**Public read-only demonstration (issue #17).** So the first
experience can be pasting a URL and asking, with nothing to install,
HTTP mode has an opt-in demonstration mode (`MCP_MODO_DEMONSTRACAO=1`
or `siconfi-mcp --transporte http --demonstracao`): a public endpoint
with no key and no account, read-only methods and tools only
(`ranking_municipios_uf` stays out, due to the cost of scanning a whole
state at the source; peers and years get a smaller cap), per-origin and
global rate limits, daily/monthly caps on requests and on Treasury API
calls, a concurrency cap, a limits page at `/demonstracao`, an open
`/health` and a simple off switch (`MCP_DEMONSTRACAO_DESLIGADA=1`). It
cannot be combined with a token, secret path or OAuth, creates no
accounts, charges nothing and does not replace the free, complete local
install. Outside the local machine it only starts with
`MCP_ALLOWED_HOSTS` and a declared monthly cost cap
(`MCP_DEMONSTRACAO_TETO_MENSAL_REAIS`, also enforced in the hosting
provider's panel). **No demonstration endpoint is hosted yet**: the
code is ready and the decision, costs, shutdown criteria and checklist
are in [docs/demonstracao-hospedada.md](docs/demonstracao-hospedada.md)
(Portuguese).

With Docker, HTTP is opt-in on the same image (the image default
remains stdio): publish the port, listen on `0.0.0.0` inside the
container and set the protection:

```bash
docker run -d -p 8000:8000 \
  -e MCP_TRANSPORT=http -e MCP_HOST=0.0.0.0 \
  -e MCP_TOKENS_POR_USUARIO="ana=<long-random-token>" \
  ghcr.io/gersonfreire/siconfi-mcp:latest
curl http://127.0.0.1:8000/health
```

Environment variables for HTTP mode: `MCP_TRANSPORT` (`stdio` default,
or `http`), `MCP_HOST` (default `127.0.0.1`), `PORT` or `MCP_PORT`
(default 8000), `MCP_HTTP_PATH` (default `/mcp`),
`MCP_TOKENS_POR_USUARIO`, `MCP_TOKEN`, `MCP_SEGREDO_URL`,
`MCP_OAUTH_ISSUER`, `MCP_OAUTH_AUDIENCE`, `MCP_OAUTH_JWKS_URL`,
`MCP_OAUTH_ESCOPOS`, `MCP_OAUTH_ALGORITMOS`, `MCP_OAUTH_RESOURCE_URL`,
`MCP_ALLOWED_HOSTS`, `MCP_PERMITIR_SEM_AUTENTICACAO`,
`MCP_PROXIES_CONFIAVEIS` and, in demonstration mode,
`MCP_MODO_DEMONSTRACAO`, `MCP_DEMONSTRACAO_TETO_MENSAL_REAIS`,
`MCP_DEMONSTRACAO_DESLIGADA` and the `MCP_DEMONSTRACAO_LIMITE_*` /
`MCP_DEMONSTRACAO_TETO_*` / `MCP_DEMONSTRACAO_MAX_SIMULTANEAS` limits.

## Documentation

- [ROADMAP.md](ROADMAP.md) — items prioritised by value and complexity
  (Portuguese)
- [CHANGELOG.md](CHANGELOG.md) — version history (Portuguese)
- [docs/seguranca-http.md](docs/seguranca-http.md) — protected HTTP mode
  security, declared limits and incident-response plan (Portuguese)
- [docs/demonstracao-hospedada.md](docs/demonstracao-hospedada.md) —
  read-only demonstration endpoint decision (issue #17): code ready,
  nothing hosted yet, caps, cost and checklist (Portuguese)
- [docs/validacao-fonte-siconfi.md](docs/validacao-fonte-siconfi.md) — source
  validation spike, what was measured and what remains unproven (Portuguese)
- [SECURITY.md](SECURITY.md) and [SUPPORT.md](SUPPORT.md) (Portuguese)

## License

MIT. See [LICENSE](LICENSE).
