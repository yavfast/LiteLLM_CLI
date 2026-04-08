# Концепція AI Domain-Specific Language (AI-DSL)  {#C_DSL_AI_DOMA_SPEC}

## 1. Мета та філософія AI-DSL  {#C_DSL_01}
Ціль **AI-DSL (AI Agent Interaction Language)** — створити універсальну, прозору та стандартизовану мову розмітки для екосистеми багатоагентних систем. Вона дозволить ШІ-агентам розуміти один одного, усвідомлювати свої ролі, управляти контекстом пам'яті, створювати суб-агентів та делегувати завдання.

**Філософія побудови AI-DSL:**
- **Звичність для LLM (Large Language Models):** Синтаксис базується на форматах, на яких моделі найкраще натреновані: комбінація **YAML** (декларативна конфігурація), **Python-like псевдокоду** (управління логікою і потоком) та **Markdown** (структурування документів та коментарів).
- **Модульність та наслідування:** Агенти можуть наслідувати навички (capabilities) від Ролей (Roles) та підключати спільні Пам'яті (Contexts).
- **Орієнтованість на дії та події:** Робочі процеси (Workflows) та Завдання (Tasks) мають чіткі входи, виходи та тригери на успіх чи помилку.
- **Простота управління (Orchestration):** Агенти можуть ініціювати (spawn) інших агентів та делегувати їм завдання за допомогою простих викликів.

### Формат збереження `.ai.md`

Усі AI-DSL файли з розширенням `.ai.md` зберігаються як Markdown fenced blocks для коректної підсвітки у редакторах.

````text
```yaml
role Researcher {
    goal: "Analyze sources"
}
```
````

Markdown fence є лише presentation-layer обгорткою. Runtime-парсери та loader-и повинні читати внутрішній DSL-вміст без зовнішніх fence-маркерів.

---

## 2. Структурні блоки (Сутності)  {#C_DSL_02}
Мова ділить систему на наступні ключові блоки:
1. `Role` (Роль) — абстрактний шаблон: навички, дозволи, інструменти.
2. `Agent` (Агент) — конкретний "виконавець" із заданим станом (belief / memory) та конкретною метою (goal).
3. `Task` (Завдання) — структурована одиниця роботи (in/out/constraints).
4. `Context` (Контекст/Пам'ять) — спільна або локальна база знань (файли, вектори, історія змін).
5. `Workflow` (Робочий процес) — логіка виконання та оркестрація завдань.
6. `Event` (Подія / Повідомлення) — спосіб комунікації (trigger, notification).

---

## 3. Синтаксис: Декларативність (YAML / JSON5) + Логіка (Псевдокод)  {#C_DSL_03}

### Розділ 1: Визначення контексту та ролей
Ця частина має бути максимально декларативною, щоб AI міг швидко прочитати "правила гри".

```yaml
# Визначення глобального контексту компанії
context ProjectMemory {
    type: "vector_db"
    source: "github_repo/docs"
    access_level: "public"
}

# Визначення Ролі (Шаблону)
role Researcher {
    description: "Спеціаліст зі збору, аналізу та фільтрації інформації з інтернету"
    thinking: "high"
    
    capabilities:
        tools: [WebSearch, ReadWebpage, SummarizeData]
        reasoning_pattern: "analytical"
        context_window: "128k"

    permissions:
        can_read: [ProjectMemory]
        can_spawn: [] # не має права створювати інших агентів
}

role Manager {
    description: "Оркестратор. Розбиває великі задачі на дрібні та управляє агентами."
    thinking: "low"
    
    capabilities:
        tools: [TaskPlanner, MemoryManager]
        reasoning_pattern: "strategic"
    
    permissions:
        can_read: [ProjectMemory]
        can_spawn: [Researcher, Writer]
        can_assign: [Task]
}
```

#### Поведінкові протоколи всередині ролей

Роль може містити не лише декларативні поля `capabilities` і `permissions`, а й перевикористовувані протоколи поведінки. Це корисно для:

- маршрутизації між різними стилями мислення (`exact`, `explore`, `bypass`);
- фіксації response-contract для user-facing ролей;
- опису перевірки evidence перед `FINAL_REPORT`;
- передачі спільних правил через inheritance замість дублювання.

Рекомендований формат — декларативний блок `protocols:` плюс компактний `python_pseudocode: |` для логіки переходів:

```yaml
role ResearchLead {
    protocols:
        grounded_reasoning_v1:
            purpose: "Вибирати між точним, exploratory або bypass режимом відповіді"
            apply_when:
                - "exact: коли відповідь має спиратися на tool results або verified artifacts"
                - "explore: коли користувачу потрібні варіанти, а не одна істина"
            response_contract:
                - "exact -> MODE, RESULT, EVIDENCE, OUTPUTS, NEXT"
                - "explore -> MODE, OPTIONS, RECOMMENDATION, ASSUMPTIONS"
            python_pseudocode: |
                mode = classify_request(user_request)
                if mode == "exact":
                    verify_evidence()
                    write_final_report()
                elif mode == "explore":
                    generate_distinct_options()
                else:
                    reply_briefly()
}
```

Такий блок не потребує окремого runtime-parser-а, якщо система завантажує role-файл як сирий AI-DSL текст у prompt. Водночас він дає стабільну структуру для нових ролей і робить response behavior явним.

#### Рівень thinking для ролей та агентів

AI-DSL також може задавати бажаний рівень model-side reasoning через поле `thinking:` у `role` або `agent` описі:

```yaml
role WeatherDispatcher {
    provider: "ollama"
    model: "qwen3:8b"
    thinking: "none"
}

agent MarketResearcher: Researcher {
    thinking: "high"
}
```

Семантика рівнів:

- `none` — thinking вимкнений; рекомендовано для детермінованих або чітко прописаних flow.
- `low` — швидкі відповіді з мінімальним reasoning budget.
- `middle` — баланс між latency та якістю для звичайних agentic workflow.
- `high` — максимум reasoning budget для складного аналізу.

Runtime мапить ці значення у provider-supported reasoning options лише тоді, коли модель їх підтримує. Якщо підтримки немає, виклик продовжується без помилки і без thinking override.

### Розділ 2: Інкапсуляція завдань (Tasks)  {#C_DSL_TASK}
Завдання в AI-DSL — це контракти. Вони визначають, що агент має отримати на вході, і що очікується на виході (з валидацією).

```yaml
task GatherMarketData {
    description: "Дослідити конкурентів на ринку штучного інтелекту"
    
    input: 
        market_segment: String
        max_competitors: Integer = 5
        
    output:
        report: Markdown
        
    constraints:
        - "Use reliable sources only"
        - "Include summary table"
        - "Wait time < 5 minutes"
}
```

### Розділ 3: Агенти та логіка (Псевдокод)
Агент — це реалізація ролі. Псевдокод відповідає за послідовні дії (Action / Plan), ухвалення рішень (`if / else`) та обробку помилок (`on_error`).

```python
agent DataExtractor: Researcher {
    # Наслідує всі дозволи та інструменти від ролі Researcher
    
    goal: "Зібрати дані про AI компанії за 2026 рік"
    
    belief:
        current_year: 2026
        target_market: "LLM Orchestration"

    action fetch_companies(market):
        query = f"top {market} companies in {self.belief.current_year}"
        results = tool.WebSearch(query)
        return tool.SummarizeData(results)

    # Логіка обробки вхідних завдань
    on_receive task(GatherMarketData as t):
        data = fetch_companies(t.input.market_segment)
        
        # Перевірка валідності перед поверненням результату
        if length(data.competitors) < t.input.max_competitors:
            tool.WebSearch("more competitors in " + t.input.market_segment) -> add to data
            
        return data as t.output.report
}
```

### Розділ 4: Делегування та координація (Комунікація ШІ)
Ось як AI-Менеджер ініціює суб-агентів, роздає завдання та збирає результати (Workflows).

```python
agent StrategyDirector: Manager {
    goal: "Створити квартальний звіт конкурентів"
    
    plan CreateQuarterlyReport():
        # 1. Структурування
        steps = tool.TaskPlanner(goal)
        
        # 2. Створення суб-агента (Spawn)
        worker = spawn agent(DataExtractor)
        
        # 3. Делегування (Delegation)
        try:
            # Асинхронний виклик (AI розуміє await)
            market_report = await worker.execute(GatherMarketData, {
                market_segment: "AI agents", 
                max_competitors: 10
            })
        except TaskFailed as e:
            # Логіка самокорекції
            log("Researcher failed: " + e.message)
            worker = spawn agent(AlternativeResearcher)
            market_report = await worker.execute(...)

        # 4. Координація з іншим агентом
        writer = spawn agent(ReportWriter)
        final_doc = await writer.execute(FormatReportTask, input=market_report)
        
        # 5. Завершення роботи суб-агентів (щоб не витрачати токени/ресурси)
        terminate(worker)
        terminate(writer)
        
        # 6. Збереження в спільну пам'ять
        Context.ProjectMemory.save(final_doc)
        return "Звіт успішно згенеровано та збережено."
}
```

---

## 4. Патерни взаємодії AI-агентів в AI-DSL  {#C_DSL_04}
Ця мова дозволяє визначати патерни поведінки безпосередньо в конфігурації. 

### 1. Peer-to-Peer (Рівний рівному)
Агенти спілкуються подіями напряму (використовуючи символ `->` для передачі повідомлень).
```python
agent A {
    on_event(DataReady) -> send message(RequestReview) to agent B
}
```

### 2. Hierarchical (Ієрархія та суб-агенти)
Використовується в компаніях AI: один Головний агент створює (spawn), інструктує (instruct) і вбиває (terminate) підлеглих.
```yaml
collaboration AI_Department {
    pattern: "hierarchical"
    supervisor: Manager
    workers: [Researcher, Writer]
    communication: "Supervisor only" # Workers не спілкуються напряму
}
```

### 3. Blackboard (Спільна дошка / Контекст)
Всі агенти моніторять спільний стан.
```python
context Blackboard {
    state: "in_progress"
    data: []
}

agent Coder {
    watch Blackboard.data:
        if new_issue_added():
            execute(FixBug)
}
```

---

## 5. Чому цей формат є оптимальним для LLM?  {#C_DSL_05}

1. **Токенізація та природне сприйняття:** Моделі типу GPT, Claude, Gemini краще і генерують, і сприймають синтаксис, схожий на YAML і Python, оскільки він має менше синтаксичного "сміття" (дужок, крапок з комою), ніж JSON або класичний C++. AI-DSL файли завантажуються напряму у контекст (system prompt / context window) моделі як звичайний текст — окремий парсер не потрібен; AI модель сама інтерпретує та виконує інструкції.
2. **Семантика дій:** Ключові слова типу `goal`, `belief`, `plan`, `spawn`, `execute` — це класичні англійські терміни з теорії BDI (Belief-Desire-Intention) агентів. LLM добре знають їх значення зі своїх навчальних даних.
3. **Обробка винятків:** Наявність логіки `try/except` або `on_failure/on_success` вбудовує рефлексію і самокорекцію на базовий рівень мови, що дозволяє агенту не просто зупинятися на помилці, а планувати альтернативний шлях.
4. **Система змінних (Opaque Variables):** AI-DSL підтримує ієрархічну систему змінних з просторами імен (`ENV`, `SECRET`, `CFG`, `SESSION`, `TASK`, `LOCAL`, `SHARED`, `RUNTIME`). Значення секретів ніколи не потрапляють у контекст LLM — LLM оперує лише символічними посиланнями `${{NS:KEY}}`. Розкриття значень відбувається виключно в `engine/tool_sandbox.py` при виконанні tool calls. Агенти взаємодіють зі змінними через вбудовані tools (`var_get`, `var_set`, `var_exists`, `var_list`, `var_delete`) та `VAR_SET:` директиви у відповідях. Детальніше: [`docs/AI_DSL_variables_concept.md`](./AI_DSL_variables_concept.md).

5. **Глобальний контекст сутностей та внутрішній стан агентів:** Кожна сутність AI-DSL має персистентний контекст (`.context.yaml`), який автоматично завантажується при старті сесії та зберігається між сесіями. Кожна роль має YAML-файл внутрішніх параметрів (`_params.yaml`) з операційними налаштуваннями. Детальніше: [`docs/AI_DSL_entity_context_concept.md`](./AI_DSL_entity_context_concept.md).
6. **Оцінка результатів та бюджетування:** Завдання мають бюджет (tokens, tool calls, cost), який розподіляється між виконавцями. Результати оцінюються супервізором за зваженими критеріями (completeness, quality, efficiency). Агенти накопичують репутацію, яка впливає на рівень довіри та доступ до ресурсів. Детальніше: [`docs/AI_DSL_evaluation_concept.md`](./AI_DSL_evaluation_concept.md).
7. **Обмеження прав доступу агентів:** Ядро примусово контролює дозволи агентів на рівні кожного tool call. Доступ до AI-DSL файлів — через спеціалізовані інструменти. Тільки Primary Agent може створювати/редагувати ролі. Жоден агент не може редагувати свою роль. Детальніше: [`docs/AI_DSL_access_control_concept.md`](./AI_DSL_access_control_concept.md).
8. **Протоколи поведінки в ролях:** Базові ролі можуть містити перевикористовувані `protocols:` блоки з response-contract і `python_pseudocode: |`. Це дозволяє стандартизувати user-facing formatting, evidence discipline і routing між різними reasoning modes без змін у Python-ядрі.

---

Відкритий стандарт **AI-DSL** спрощує створення промптів для мультиагентних пайплайнів: ви можете просто скопіювати опис цієї мови в System Prompt вашого фреймворку, і ваші моделі відразу зрозуміють, як розподіляти ролі та ставити одне одному завдання.