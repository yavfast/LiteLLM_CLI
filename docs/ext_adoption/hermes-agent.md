# Adoption Notes: hermes-agent → LiteLLM_CLI

> **Тип документа:** аналітичний (read-only advisory, не є частиною dev-flow gates)
> **Джерело:** [ext_repos/hermes-agent/](../../ext_repos/hermes-agent/) — [hermes-agent.concept.md](../../ext_repos/hermes-agent.concept.md)
> **Upstream:** https://github.com/NousResearch/hermes-agent (commit 73bccc94)
> **Аналіз:** 2026-04-18
> **Пов'язані документи проєкту:**
> - [docs/llmc_runtime.concept.md](../llmc_runtime.concept.md) — поточний концепт runtime
> - [docs/llmc_runtime.sp.md](../llmc_runtime.sp.md) — специфікація контрактів
> - [docs/LiteLLM_CLI.concept.md](../LiteLLM_CLI.concept.md) — продуктовий концепт
> - [.dev_flow/rules/](../../.dev_flow/rules/) — існуючі правила проєкту
> - [.dev_flow/skills/](../../.dev_flow/skills/) — доменні знання

## Мета документа

Зафіксувати, які архітектурні ідеї, патерни та модулі з Hermes Agent
мають сенс адаптувати у LiteLLM_CLI. Документ — **радник**, не план
імплементації: кожна з виділених ідей за потреби проходить повний
dev-flow pipeline (`concept → spec → plan → implement`).

## Контекст: що вже є в LiteLLM_CLI

Поточна архітектура runtime ([llmc_runtime.concept.md](../llmc_runtime.concept.md)):

- Чотиришарова збірка контексту: `system_core`, `project_state`, `topic_context`, `active_window` ([C_LLMC_02_01](../llmc_runtime.concept.md))
- JSONL-персистентність сесій, markdown-снапшоти project/topic контексту ([C_LLMC_01_02](../llmc_runtime.concept.md))
- LiteLLM як провайдер-абстракція; модель обирається через конфіг
- Структурована LLM-відповідь (`user_meta`, `assistant_meta`, `response`) ([C_LLMC_02_02](../llmc_runtime.concept.md))
- Tool execution у двох режимах: preflight-keywords + LiteLLM function calling ([C_LLMC_02_04](../llmc_runtime.concept.md))
- Делегування через spawn окремого `llmc run` процесу з іншою роллю ([C_LLMC_01_05](../llmc_runtime.concept.md))
- Ролі як markdown-файли, вибір через tag-heuristics ([C_LLMC_02_05](../llmc_runtime.concept.md))
- Активна розробка: власний TUI ([src/llmc/tui.py](../../src/llmc/tui.py), untracked)

---

## 🎯 Найбільш релевантне (прямі виграші)

### 1. Центральний реєстр інструментів з авто-реєстрацією

**У hermes:** [tools/registry.py](../../ext_repos/hermes-agent/tools/) —
`registry.register(...)` викликається на імпорті модуля. Новий tool = 2 файли
(власний tool-скрипт + один рядок у `toolsets.py`). JSON Schema
генерується з type-hints автоматично.

**Чому для llmc:** Tool integration зараз «вшита» в [app.py](../../src/llmc/app.py) /
[utils.py](../../src/llmc/utils.py) — немає плагін-механізму. Додавання нового
інструменту потребує змін у кількох місцях.

**Що взяти:**
- `src/llmc/tools/` як пакет
- декоратор `@register_tool` → реєстр при імпорті
- авто-discovery через `pkgutil.walk_packages(tools.__path__)`
- один tool = один файл із схемою + handler

**Зв'язок зі спеком:** [C_LLMC_02_04](../llmc_runtime.concept.md) — tool integration modes.

### 2. Єдиний COMMAND_REGISTRY як джерело істини для CLI / REPL / TUI

**У hermes:** [hermes_cli/commands.py](../../ext_repos/hermes-agent/hermes_cli/) —
плоский список `CommandDef`-об'єктів. З нього автоматично виводяться
CLI-диспетчер, gateway-диспетчер, `/help`, Telegram BotCommand-меню,
автокомплітер prompt_toolkit.

**Чому для llmc:** слеш-команди зараз розпорошені у [app.py](../../src/llmc/app.py) і
[console.py](../../src/llmc/console.py). З появою TUI ([src/llmc/tui.py](../../src/llmc/tui.py)) буде
третє місце з дублюванням команд.

**Що взяти:**
- `src/llmc/commands.py` з `COMMAND_REGISTRY: list[CommandDef]`
- `CommandDef(name, aliases, handler, help, completer)`
- зробити ДО мерджу TUI — інакше дублювання закріпиться

**Ефект:** додавання аліасу — один рядок у всіх UI одночасно.

### 3. Патерн `[SILENT]` для моніторингових завдань

**У hermes:** агент повертає рядок `[SILENT]` коли немає змін; шлюз
розпізнає маркер і пропускає доставку. Дозволяє LLM семантично
вирішувати, чи подія варта сповіщення.

**Чому для llmc:** делегування ролі через окремий `llmc run` процес
([C_LLMC_01_05](../llmc_runtime.concept.md)) — готова основа для сценаріїв моніторингу.
Якщо додасте scheduling — без цього патерну буде шум.

**Що взяти:** ~10 рядків у точці після LLM-відповіді — парсити маркер,
повертати `None` / exit code 0 без виводу.

### 4. Redaction на display-layer

**У hermes:** [agent/redact.py](../../ext_repos/hermes-agent/agent/) стрипає секрето-подібні
патерни (API-ключі, токени) перед виведенням на термінал / шлюз. Важливо:
redaction діє **тільки на display layer** — внутрішні значення залишаються
цілими для внутрішніх операцій.

**Чому для llmc:** JSONL-персистентність ([C_LLMC_03_02](../llmc_runtime.concept.md))
легко закарбує секрети в історії сесій, особливо при роботі з
[web_search тулом](../../src/llmc/utils.py), де користувач може випадково
вставити ключ у промпт.

**Що взяти:**
- `src/llmc/redact.py` з регулярками для OpenAI (`sk-...`), Anthropic (`sk-ant-...`),
  GitHub (`ghp_...`, `gho_...`), JWT, generic hex-tokens ≥ 32
- прогонка перед записом у JSONL (storage.py)
- прогонка перед рендерингом у console.py / tui.py

### 5. Автономне формування навичок (closed learning loop)

**У hermes:** дві пов'язані концепції утворюють замкнений цикл навчання:
- **Concept 1 — Closed Learning Loop:** hermes замикає чотири петлі одночасно:
  агент-кураторська пам'ять із періодичними self-nudge-нагадуваннями, автономне
  створення нових скілів після завершення складних задач, self-improvement
  скілів під час їх використання (edit-in-place), FTS5-пошук по минулих
  розмовах із LLM-підсумовуванням. Компетенції ростуть з експлуатацією.
- **Concept 6 — Skills as Procedural Memory:** скіл — не плагін, а "закарбована
  процедура" у форматі [agentskills.io](https://agentskills.io). Сховище:
  [skills/](../../ext_repos/hermes-agent/skills/) (вбудовані, 26 категорій) і
  [optional-skills/](../../ext_repos/hermes-agent/optional-skills/) (опційні).
  Ключовий момент: **після складної задачі агент сам пропонує** "давай оформимо
  те, що я щойно зробив, як скіл".

У hermes скіли інжектяться як `user`-повідомлення (не `system`), щоб не ламати
кеш — для llmc ця механіка не важлива ([C_LLMC_01_08](../llmc_runtime.concept.md)
явно деприоритизує caching), тож можна інжектити де зручніше.

**Чому для llmc:** частина інфраструктури вже є і просто не дотягнута до
procedural memory:
- [C_LLMC_02_03](../llmc_runtime.concept.md) уже промоутить high-importance
  assistant-повідомлення у project/topic markdown-снапшоти — це декларативна
  пам'ять.
- [C_LLMC_02_05](../llmc_runtime.concept.md) уже тримає ролі як markdown-файли
  з tag-heuristics — це вже "форматований виконуваний артефакт", дуже близько
  до hermes-скіла.
- Відсутня ланка: **момент автономного формалізації** — коли агент (або код
  llmc-а поверх нього) бачить, що щойно завершилась процедура, яку варто
  зафіксувати не як markdown-снапшот контексту, а як перевикористовуваний
  артефакт знань.

Це узгоджується з [C_LLMC_01_07](../llmc_runtime.concept.md) (continuous
session як дослідницька концепція): накопичення скілів — це природне
продовження ідеї, що компетенції агента зростають від сесії до сесії, навіть
коли контекст кожного ходу перезбирається з нуля.

**Що взяти:**
- Окрема директорія `skills/` у корені сесії або проєкту — спочатку сумісна
  з agentskills.io (YAML frontmatter + markdown body), щоб майбутня
  інтероперабельність була дешевою.
- Розширення structured-response контракту
  ([C_LLMC_02_02](../llmc_runtime.concept.md)): новий опційний блок
  `assistant_meta.skill_candidate` з полями `{name, summary, steps,
  trigger_tags, confidence}`. Модель пропонує скіл у JSON тим самим ходом,
  що й відповідь — не потрібен окремий LLM-виклик.
- Heuristic-фільтр: формалізувати тільки якщо
  `content_score.value ≥ threshold` AND кількість кроків у trace ≥ N AND
  немає вже існуючого скіла з ≥ X% перекриттям `trigger_tags`.
- Інжектити релевантні скіли у `topic_context` при наступних сесіях через
  той самий scoring-механізм, що й для markdown-снапшотів — жодного нового
  layer'а не потрібно.
- Промпт-пропозиція: slash-команда `/skillify` в REPL/TUI, що просить агента
  оглянути останні N ходів і запропонувати скіл-чернетку; користувач
  затверджує/редагує перед записом.
- Edit-in-place: дозволити `skill_candidate` посилатися на вже існуючий
  скіл (`updates: <skill-id>`) з описом змін — тоді оновлення — це просто
  accepted diff.

**Зв'язок зі специфікацією:** зачіпає
[C_LLMC_02_02](../llmc_runtime.concept.md) (контракт відповіді),
[C_LLMC_02_03](../llmc_runtime.concept.md) (persistence loop),
[C_LLMC_02_05](../llmc_runtime.concept.md) (role resolution — скіли можна
підключати по тій же логіці тегів).

**Вартість:** 3-5 днів на MVP (новий розділ відповіді + `/skillify`
+ storage + ін'єкція в topic_context). Окремо — UX для затвердження.
**Ризик:** помірний — впливає на головний контракт відповіді
([SP_LLMC...](../llmc_runtime.sp.md)), потребує версіонування схеми. Безпечно
відкочується, якщо модель не повертає `skill_candidate` — fallback на поточну
поведінку.

---

## 🔧 Середня релевантність (потребує рішення)

### 5. Профілі через env-override до імпортів

**У hermes:** `HERMES_HOME` встановлюється **до** module-level імпортів
через `_apply_profile_override()`. 119+ викликів `get_hermes_home()` автоматично
отримують правильний шлях без передачі контексту по дереву викликів.

**Чому для llmc:** шляхи до `contexts/`, сесій зараз жорстко прив'язані.
Якщо колись з'явиться потреба "робочий/особистий профіль" — цей патерн
готовий.

**Вердикт:** відкласти. Взяти коли з'явиться реальна потреба
мульти-профілю. Документувати як future option у концепті.

### 6. Model-per-task / model-per-role

**У hermes:** кожна автоматизація/скіл може мати власну модель (cheap
Sonnet для triage, DeepSeek для моніторингу цін, local Qwen для code review).

**Чому для llmc:** LiteLLM підтримує це з коробки. Ролі
([C_LLMC_02_05](../llmc_runtime.concept.md)) зараз використовують глобальний default model.

**Що взяти:**
- у frontmatter ролі — `model: openrouter/deepseek-chat`
- fallback на `AppConfig.default_model`
- оновити spec [SP_LLMC...](../llmc_runtime.sp.md) з новим полем frontmatter

**Вартість:** 0.5 дня, мінорний вплив на контракт ролі.

### 7. Approval system (break-glass mode)

**У hermes:** [tools/approval.py](../../ext_repos/hermes-agent/tools/) — три режими
(`on` / `auto` / `off`), окремий модуль-security-boundary, явно задокументований
"break-glass" режим для автоматизації без людини.

**Чому для llmc:** зараз інструменти безпечні (web search, system status).
Коли з'являться shell-exec / file-write tools — обов'язково.

**Вердикт:** відкласти. Додати разом з першим небезпечним інструментом.

### 8. Script-preprocessing у routines

**У hermes:** в cron-job Python-скрипт виконується ПЕРЕД агентом,
stdout стає контекстом. Розділяє механічну роботу (fetch, diff, compute)
від токен-дорогого reasoning.

**Чому для llmc:** проєкт не має cron-функціоналу. Якщо буде — цей патерн
економить вартість інференсу.

**Вердикт:** відкласти до моменту появи scheduling-спецу.

---

## ❌ Менш релевантне / не брати

| Ідея з hermes | Причина не брати |
|---|---|
| Політика "Prompt Caching Must Not Break" (frozen prefix, no mid-session context rebuild) | Прямо суперечить [C_LLMC_01_06](../llmc_runtime.concept.md) (сумісність із моделями на 8K-32K), [C_LLMC_01_07](../llmc_runtime.concept.md) (continuous session з динамічно топіко-орієнтованим контекстом) та [C_LLMC_01_08](../llmc_runtime.concept.md) (prompt caching бажаний, але явно деприоритизований). Компактність і топіко-адаптивність не підлягають обміну на cache hits. |
| Gateway для 7 месенджерів (Telegram, Discord, Slack, WhatsApp, Signal, Email, HA) | llmc — terminal-first локальний клієнт, це роздуває scope і суперечить [C_LLMC_01_02](../llmc_runtime.concept.md) |
| Two-process TUI (Node.js Ink + Python JSON-RPC) | Ваш TUI у [src/llmc/tui.py](../../src/llmc/tui.py) — Python (Textual/Rich). Моно-мовний простіший |
| Atropos / RL-інфраструктура, trajectory_compressor, batch_runner | llmc не є дослідницьким інструментом для тренування моделей |
| Skin engine з YAML-темами, обличчя спінера, emoji-per-tool | Overkill для поточного scope CLI-клієнта |
| Honcho dual-peer user modeling | Складний зовнішній сервіс; ваше рішення зі scored markdown context простіше й відповідає [C_LLMC_01_02](../llmc_runtime.concept.md) "cheap persistence" |
| MCP integration з OSV malware check | MCP не у scope llmc поточно |
| Subagent delegation з блок-листом інструментів (MAX_DEPTH=2) | Ваше делегування через spawn процесу природньо ізольоване — блок-лист не додає value |
| `tinker-atropos`, `mini_swe_runner` | Дослідницькі runner-и, не релевантно |

---

## 💡 Похідні ідеї (синтез)

Нові ідеї для розвитку llmc, які виникли при зіставленні концепцій hermes-agent
з поточним станом llmc, але яких немає як готового рішення у hermes. Кожна
ідея позначає своє джерело натхнення, щоб читач не сплутав синтез із прямим
запозиченням.

### 💡 A. Skill crystallization як тригер компактизації контексту

- **Ідея:** коли формалізується новий скіл (див. пункт #5 вище), відповідні
  сирі `topic_context` повідомлення, що його породили, можна видалити з
  scored-пам'яті — адже їхнє знання вже закарбоване у перевикористовуваному
  артефакті. Це природний цикл "сире → стиснене → видалене", який водночас
  звільняє бюджет контексту й унеможливлює дублювання.
- **Inspired by:** hermes Concept 1 (closed learning loop) + Concept 6
  (skills as procedural memory); llmc [C_LLMC_01_06](../llmc_runtime.concept.md)
  (компактність) + [C_LLMC_05_03](../llmc_runtime.concept.md) (compaction
  favors continuity over perfect recall).
- **Чому цікаво для llmc:** для 8K-32K моделей кожен звільнений токен
  критичний. Hermes цього не робить — у них кеш важливіший за компактність;
  у llmc навпаки, і скіл-кристалізація стає потужним інструментом, якого в
  hermes архітектурно не може бути.
- **Що це вимагає:** експеримент — фіксувати перед/після формалізації
  скіла, як змінюється якість відповіді на подібні запити через тиждень.
  Ризик регресії якщо сирий контекст містив нюанси, які скіл не вловив.

### 💡 B. Scored-memory як уніфікована підкладка для skills, roles і topic-snapshot

- **Ідея:** у hermes скіли, пам'ять і user-модель — три окремі підсистеми
  (skills/, MEMORY.md, Honcho). У llmc усі три артефакти — markdown із
  тегами і скорами, тож їх можна уніфікувати під одним scoring-ом:
  (a) `role` — скор ≥ 0.9, завжди інжектиться в `system_core`;
  (b) `skill` — скор залежить від tag-match із поточною темою,
  інжектиться в `topic_context` за потреби;
  (c) `snapshot` — сирий історичний контекст з freshness-decay.
  Артефакти одного типу, різна політика відбору.
- **Inspired by:** hermes Concept 1 (memory curation) + Concept 6 (skills);
  llmc [C_LLMC_02_01](../llmc_runtime.concept.md) (чотиришарова збірка з
  єдиним scoring-ом) + [C_LLMC_02_05](../llmc_runtime.concept.md) (ролі як
  markdown-файли).
- **Чому цікаво для llmc:** замість додавання "нового типу артефакту"
  (скіли) маємо єдиний механізм, де поведінкова різниця — це політика
  скорингу, а не окремий pipeline. Менше коду, легше експериментувати
  (продемонструвати: "роль — це скіл із hard-coded скором 1.0").
- **Що це вимагає:** перегляд онтології — що таке "role" vs "skill" vs
  "snapshot" у термінах scoring-параметрів. Можливо виявиться, що одна
  з категорій зайва. Ризик надмірної абстракції — якщо різниця між role
  і skill принципова (наприклад, role має fine-tune персони, скіл — суто
  процедури), їх не варто плавити в одне.

---

## 📋 Рекомендований порядок дій

Сортовано за співвідношенням ефект / вартість:

| # | Зміна | Файли | Рекомендована phase | Estimate |
|---|-------|-------|---------------------|----------|
| 1 | `[SILENT]` маркер для моніторингу | точка після LLM-відповіді | `/dev-flow implement` | 1 година |
| 2 | Secrets redaction module | `src/llmc/redact.py`, [storage.py](../../src/llmc/storage.py), [console.py](../../src/llmc/console.py) | `/dev-flow implement` | 2-3 години |
| 3 | `COMMAND_REGISTRY` до мерджу TUI | `src/llmc/commands.py`, [app.py](../../src/llmc/app.py), [console.py](../../src/llmc/console.py), [tui.py](../../src/llmc/tui.py) | `/dev-flow plan` → `implement` | 0.5 дня |
| 4 | Model-per-role у frontmatter | role files, [app.py](../../src/llmc/app.py), [llmc_runtime.sp.md](../llmc_runtime.sp.md) | `/dev-flow spec` → `implement` | 0.5 дня |
| 5 | Auto-discovery tool registry | `src/llmc/tools/*` | `/dev-flow concept` → `plan` → `implement` | 1 день |
| 6 | Автономне формування навичок (skill_candidate у відповіді + `/skillify` + storage + ін'єкція) | `src/llmc/models.py` (контракт), `src/llmc/context.py`, новий `src/llmc/skills.py`, `src/llmc/app.py`, `skills/` | `/dev-flow concept` → `spec` → `plan` → `implement` | 3-5 днів (MVP) |
| 7 | 💡 Skill crystallization → compaction (див. "Похідні ідеї A") | `src/llmc/context.py`, `src/llmc/storage.py` | після #6; спершу `/dev-flow concept` (експериментальна гіпотеза) | 1-2 дні |

**Блокери / залежності:**
- #3 (COMMAND_REGISTRY) потрібно виконати до мерджу TUI, інакше дублювання закріпиться.
- #5 (tool registry) зачіпає [C_LLMC_02_04](../llmc_runtime.concept.md) — потребує оновлення контракту в [llmc_runtime.sp.md](../llmc_runtime.sp.md).
- #6 (формування навичок) зачіпає [C_LLMC_02_02](../llmc_runtime.concept.md) (structured response contract) — потрібне версіонування схеми; безпечно розгортається завдяки fallback-поведінці.
- #7 залежить від #6 і є гіпотезою з похідних ідей — прогнати на A/B перед масовим увімкненням.

---

## Джерела

- **Проєкт hermes-agent:** [ext_repos/hermes-agent/](../../ext_repos/hermes-agent/)
  - [README.md](../../ext_repos/hermes-agent/README.md), [AGENTS.md](../../ext_repos/hermes-agent/AGENTS.md)
  - [tools/registry.py](../../ext_repos/hermes-agent/tools/registry.py), [hermes_cli/commands.py](../../ext_repos/hermes-agent/hermes_cli/commands.py)
  - [agent/redact.py](../../ext_repos/hermes-agent/agent/redact.py), [tools/approval.py](../../ext_repos/hermes-agent/tools/approval.py)
  - [docs/honcho-integration-spec.md](../../ext_repos/hermes-agent/docs/)
  - [hermes-already-has-routines.md](../../ext_repos/hermes-agent/hermes-already-has-routines.md)
- **Концептуальний аналіз hermes:** [ext_repos/hermes-agent.concept.md](../../ext_repos/hermes-agent.concept.md)
- **Документи LiteLLM_CLI:**
  - [docs/_index.md](../_index.md)
  - [docs/llmc_runtime.concept.md](../llmc_runtime.concept.md)
  - [docs/llmc_runtime.sp.md](../llmc_runtime.sp.md)
  - [docs/LiteLLM_CLI.concept.md](../LiteLLM_CLI.concept.md)
- **Upstream:** https://github.com/NousResearch/hermes-agent

## Changelog

- 2026-04-18 (rev. 3): Додано HIGH-пункт #5 "Автономне формування навичок" (поєднання hermes Concept 1 closed learning loop + Concept 6 skills as procedural memory). Додано розділ "💡 Похідні ідеї" з двома гіпотезами: (A) skill crystallization як тригер компактизації, (B) уніфікація roles/skills/snapshots через scored-memory. Таблицю пріоритетів розширено пунктами #6 і #7.
- 2026-04-18 (rev. 2): Prompt-caching-рекомендацію перенесено з HIGH-релевантності в "не брати" у відповідності з новими драйверами концепту llmc ([C_LLMC_01_06] компактність заради 8K-32K моделей, [C_LLMC_01_07] continuous session з динамічним топіко-контекстом, [C_LLMC_01_08] caching deprioritized). Перенумеровано пункти, оновлено таблицю пріоритетів.
- 2026-04-18: початковий документ — аналіз релевантних для llmc ідей з hermes-agent v0.10.0 (commit 73bccc94).
