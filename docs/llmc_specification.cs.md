# llmc — Minimalist Context-Aware LLM Client  {#S_LLMC}
# Специфікація AI-DSL  {#S_LLMC_SPEC}

---

## Метадані  {#S_LLMC_META}

```yaml
role: SpecArchitect
goal: >
  Повна специфікація архітектури llmc — термінального LLM-клієнта
  з динамічним контекстом, AI-DSL ролями та субагентами.

context:
  language_standards:
    syntax: "YAML (Metadata) + Markdown (Structure) + Pseudo-code (Logic)"
    file_extension: ".cs.md"
  naming_conventions: CamelCase для ролей та моделей, snake_case для змінних та завдань.
  references:
    - "[Концепція проєкту](./project_concept.md)"
    - "[AI-DSL мова](./AI_DSL_concept.md)"
    - "[Специфікація AI-DSL](./AI_DSL_specifications_concept.md)"
```

---

## 1. Ролі  {#S_LLMC_ROLES}

### 1.1. MainAgent  {#S_LLMC_R_MAIN}

```yaml
role MainAgent {
    description: "Головний агент llmc. Оркестрація діалогу, управління контекстом, делегування задач."
    thinking: "middle"

    capabilities:
        tools: [Shell, FileRead, FileWrite, WebSearch, ContextManager]
        reasoning_pattern: "strategic"
        context_window: "${{CFG:token_budget}}"

    permissions:
        can_read: [ProjectContext, TopicContext, RoleContext]
        can_write: [ProjectContext, TopicContext]
        can_spawn: [CodeReviewer, Researcher, Refactorer]

    skills:
        auto_load_from: "contexts/projects/{active_project}/skills/"

    protocols:
        inline_meta_processing:
            purpose: "Генерувати мета-дані для кожного повідомлення"
            response_contract:
                - "user_meta: tags, summary, scores (value + optional detailed), context, tag_scores"
                - "assistant_meta: tags, summary, scores (value + optional detailed), context, tag_scores"
                - "response: текст відповіді"
}
```

### 1.2. CodeReviewer  {#S_LLMC_R_REVIEWER}

```yaml
role CodeReviewer {
    description: "Субагент: аналіз та рев'ю коду. Фокус на якості, безпеці, стилі."
    thinking: "high"

    capabilities:
        tools: [FileRead, Shell]
        reasoning_pattern: "analytical"

    permissions:
        can_read: [ProjectContext]
        can_write: []
        can_spawn: []

    constraints:
        - "Не змінювати файли, тільки аналізувати"
        - "Результат — структурований звіт"
}
```

### 1.3. Researcher  {#S_LLMC_R_RESEARCHER}

```yaml
role Researcher {
    description: "Субагент: пошук та аналіз інформації."
    thinking: "high"

    capabilities:
        tools: [WebSearch, FileRead]
        reasoning_pattern: "analytical"

    permissions:
        can_read: [ProjectContext, TopicContext]
        can_write: []
        can_spawn: []

    constraints:
        - "Повертати лише перевірені факти"
        - "Результат — стислий звіт з джерелами"
}
```

### 1.4. Refactorer  {#S_LLMC_R_REFACTORER}

```yaml
role Refactorer {
    description: "Субагент: рефакторинг коду згідно з конвенціями проєкту."
    thinking: "middle"

    capabilities:
        tools: [FileRead, FileWrite, Shell]
        reasoning_pattern: "systematic"

    permissions:
        can_read: [ProjectContext]
        can_write: []
        can_spawn: []

    constraints:
        - "Не змінювати поведінку (behavior-preserving)"
        - "Результат — diff із поясненнями"
}
```

---

## 2. Моделі даних  {#S_LLMC_MODELS}

### 2.1. Message  {#S_LLMC_M_MSG}

```yaml
model Message {
    role: String @required                  # "user" | "assistant" | "system"
    content: String @required               # Текст повідомлення
    meta: MessageMeta                       # Мета-дані (теги, summary, scores)
    ts: DateTime @required                  # Мітка часу
    pinned: Boolean = false                 # Context Pinning
    token_count: Integer                    # Кількість токенів
}
```

### 2.2. MessageMeta  {#S_LLMC_M_META}

```yaml
model MessageMeta {
    tags: List[String] @required            # ["#css", "#ui", "#code"]
    summary: String @required @maxLength(200) # Семантична суть повідомлення
    scores: ContentScores @required         # value (обов'язковий) + опціональні детальні оцінки
    context: String                         # "project:ui-kit", "task:refactor"
    tag_scores: Map[String, Float]          # {"#css": 0.9, "#ui": 0.6}
}

model ContentScores {
    value: Float @required                  # 0.0–1.0, загальна цінність повідомлення
    # Опціональні детальні оцінки (заповнюються лише коли доречні):
    # Quality: credibility, completeness, timeliness, accuracy
    # Presentation: objectivity, conciseness, clarity, structure
    # Impact: significance, urgency, originality, contextuality
    # Ethics: bias_free, anti_clickbait, practical_utility
    # Verification: authority, verifiability
}
```

### 2.3. Session  {#S_LLMC_M_SESSION}

```yaml
model Session {
    id: String @required                    # Унікальний ідентифікатор
    date: Date @required                    # Дата створення
    messages: List[Message]                 # Повідомлення сесії
    active_tags: List[String]               # Поточні активні теги
    token_usage: Integer                    # Загальне використання токенів
    file_path: String                       # Шлях до JSONL-файлу
}
```

### 2.4. ContextLayer  {#S_LLMC_M_LAYER}

```yaml
model ContextLayer {
    name: String @required                  # "system_core" | "project_state" | "topic_context" | "active_window"
    budget_pct: Integer @required           # Відсоток бюджету токенів
    content: String                         # Зібраний контент шару
    token_count: Integer                    # Фактичне використання
}
```

### 2.5. ContextAssembly  {#S_LLMC_M_ASSEMBLY}

```yaml
model ContextAssembly {
    token_budget: Integer @required         # Жорсткий ліміт токенів
    layers: List[ContextLayer] @required    # 4 шари контексту
        - { name: "system_core",     budget_pct: "${{CFG:system_core_pct}}" }
        - { name: "project_state",   budget_pct: "${{CFG:project_state_pct}}" }
        - { name: "topic_context",   budget_pct: "${{CFG:topic_context_pct}}" }
        - { name: "active_window",   budget_pct: "${{CFG:active_window_pct}}" }
    pinned_messages: List[Message]          # Закріплені повідомлення (завжди включені)
}
```

### 2.6. RoleDefinition  {#S_LLMC_M_ROLE}

```yaml
model RoleDefinition {
    name: String @required                  # CamelCase назва ролі
    description: String @required           # Опис ролі для системного промпту
    thinking: String = "middle"             # "none" | "low" | "middle" | "high"
    capabilities: RoleCapabilities @required
    permissions: RolePermissions @required
    constraints: List[String]               # Обмеження ролі
    skills_path: String                     # Шлях до навичок
    context_path: String                    # Шлях до контексту ролі
}
```

### 2.7. Config  {#S_LLMC_M_CONFIG}

```yaml
model Config {
    general:
        default_model: String @required     # "ollama/qwen3:8b"
        token_budget: Integer = 8192
        theme: String = "dark"
        auto_save: Boolean = true

    context:
        system_core_pct: Integer = 5
        project_state_pct: Integer = 25
        topic_context_pct: Integer = 30
        active_window_pct: Integer = 40

    tools:
        auto_approve: Boolean = false       # YOLO mode
        shell_timeout: Integer = 30         # секунд
        output_max_lines: Integer = 50

    providers: Map[String, ProviderConfig]  # ollama, openai тощо
}
```

---

## 3. Контексти  {#S_LLMC_CONTEXTS}

### 3.1. ProjectContext  {#S_LLMC_C_PROJECT}

```yaml
context ProjectContext {
    type: "markdown_files"
    source: "contexts/projects/{project_name}/"
    access_level: "read_write"

    structure:
        - "_state.md"                       # Загальний стан проєкту
        - "architecture.md"                 # Архітектурні рішення
        - "skills/*.md"                     # Навички проєкту (auto-load)

    update_rules:
        trigger: "importance >= 0.6 AND tags match"
        action: "append_or_create"
}
```

### 3.2. TopicContext  {#S_LLMC_C_TOPIC}

```yaml
context TopicContext {
    type: "markdown_files"
    source: "contexts/topics/"
    access_level: "read_write"

    update_rules:
        trigger: "new tags with importance >= 0.7"
        action: "create_new_file"
        hygiene: "periodic cleanup of stale entries"
}
```

### 3.3. RoleContext  {#S_LLMC_C_ROLE}

```yaml
context RoleContext {
    type: "markdown_files"
    source: "roles/_contexts/{role_name}.context.md"
    access_level: "read_only"  # для субагента; MainAgent може оновлювати

    update_rules:
        trigger: "after subagent task completion with importance >= 0.6"
        action: "update_patterns_and_errors"
}
```

### 3.4. SessionStore  {#S_LLMC_C_SESSION}

```yaml
context SessionStore {
    type: "jsonl"
    source: "sessions/{date}.jsonl"
    access_level: "append_only"

    format:
        each_line: "JSON object with role, content, meta, ts"
    retention: "unlimited"
}
```

---

## 4. Завдання (Tasks)  {#S_LLMC_TASKS}

### 4.1. ProcessUserMessage  {#S_LLMC_T_PROCESS}

```yaml
task ProcessUserMessage {
    description: "Обробити повідомлення користувача: зібрати контекст, надіслати до LLM, зберегти результат."

    input:
        user_message: String @required
        attached_files: List[FilePath]      # @-посилання на файли
        active_session: Session @required

    output:
        llm_response: String @required
        user_meta: MessageMeta @required
        assistant_meta: MessageMeta @required

    constraints:
        - "Загальний контекст ≤ ${{CFG:token_budget}} токенів"
        - "Відповідь має містити структуровані meta-дані"
        - "Мета-обробка — інлайн у відповіді LLM"

    steps: |
        1. Парсинг @-посилань та slash-команд з user_message.
        2. Пошук релевантних повідомлень за тегами + scoring (TopicContext).
        3. Збірка промпту з 4 шарів (ContextAssembly) з урахуванням бюджету.
        4. Надсилання промпту до LLM.
        5. Парсинг відповіді: витягнути response, user_meta, assistant_meta.
        6. Збереження обох повідомлень + мета у SessionStore (JSONL).
        7. Оновлення контекстів (якщо importance ≥ 0.5).
        8. Оновлення Status Bar (токени, шари).
}
```

### 4.2. AssembleContext  {#S_LLMC_T_CONTEXT}

```yaml
task AssembleContext {
    description: "Зібрати контекст для запиту до LLM з 4 шарів відповідно до бюджету."

    input:
        session: Session @required
        current_tags: List[String]
        pinned: List[Message]
        token_budget: Integer @required

    output:
        assembly: ContextAssembly @required

    constraints:
        - "Сума токенів усіх шарів ≤ token_budget"
        - "Pinned повідомлення включаються завжди"
        - "Topic Context фільтрується за tag_scores та свіжістю"

    steps: |
        1. Завантажити System Core (role prompt + constraints).
        2. Завантажити Project/Task State з ProjectContext.
        3. Вибрати Top-N релевантних повідомлень для Topic Context (scoring).
        4. Додати останні 2–4 повідомлення до Active Window.
        5. Якщо перевищено бюджет → стиснення через summarization.
        6. Додати pinned повідомлення.
}
```

### 4.3. SpawnSubAgent  {#S_LLMC_T_SPAWN}

```yaml
task SpawnSubAgent {
    description: "Створити субагента з відповідною роллю та мінімальним контекстом."

    input:
        task_description: String @required
        task_tags: List[String] @required
        parent_context: ContextAssembly

    output:
        result: String @required            # Фінальний результат субагента

    constraints:
        - "Субагент отримує тільки: роль + завдання + мінімальний контекст"
        - "Лог роздумів субагента НЕ потрапляє в основний контекст"
        - "Субагент не може створювати інших субагентів (якщо роль не дозволяє)"

    steps: |
        1. Визначити тип задачі за тегами.
        2. Обрати роль з roles/ за збігом capabilities.
        3. Завантажити контекст ролі (_contexts/{role}.context.md).
        4. Завантажити релевантні skills з проєкту.
        5. Сформувати системний промпт = role + skills + role_context.
        6. Запустити ізольований процес llmc з промптом + завданням.
        7. Дочекатися результату, повернути лише фінальну відповідь.
        8. Оновити контекст ролі (якщо importance ≥ 0.5).
}
```

### 4.4. ScoreMessage  {#S_LLMC_T_SCORE}

```yaml
task ScoreMessage {
    description: "Розрахувати скоринг повідомлення для включення в Topic Context."

    input:
        message: Message @required
        current_tags: List[String] @required
        current_time: DateTime @required

    output:
        score: Float @required              # 0.0 … 1.0

    steps: |
        1. freshness = decay_function(current_time - message.ts)
        2. tag_relevance = average(tag_scores для тегів, що збігаються з current_tags)
        3. importance = message.meta.importance (composite з detailed scores або value fallback)
        4. score = 0.15 * freshness + 0.40 * tag_relevance + 0.15 * keyword_overlap + 0.30 * importance + context_boost
           де w1=0.2, w2=0.5, w3=0.3 (налаштовувані)
}
```

### 4.5. CompactSession  {#S_LLMC_T_COMPACT}

```yaml
task CompactSession {
    description: "Стиснути старі повідомлення через сумарізацію."

    input:
        session: Session @required
        keep_last_n: Integer = 4            # Повідомлення у Active Window

    output:
        compacted_session: Session @required

    constraints:
        - "Зберегти pinned повідомлення без змін"
        - "Замінити старші повідомлення на їхні summary"

    steps: |
        1. Відділити останні keep_last_n повідомлень.
        2. Відділити pinned повідомлення.
        3. Решту замінити на однорядкові summary з їхніх meta.summary.
        4. Зберегти оновлений JSONL-файл.
}
```

---

## 5. Інструменти (Tools)  {#S_LLMC_TOOLS}

### 5.1. Shell  {#S_LLMC_TOOL_SHELL}

```yaml
tool Shell {
    description: "Виконання команд терміналу."

    input:
        command: String @required
        timeout: Integer = "${{CFG:shell_timeout}}"

    output:
        stdout: String
        stderr: String
        exit_code: Integer

    constraints:
        - "Потребує підтвердження користувача (якщо auto_approve = false)"
        - "Вивід > ${{CFG:output_max_lines}} рядків → автоматичне стиснення"

    on_failure:
        action: "summarize_error"
        fallback: "Показати останні 5 рядків stderr"
}
```

### 5.2. FileRead  {#S_LLMC_TOOL_FREAD}

```yaml
tool FileRead {
    description: "Читання вмісту файлу."

    input:
        path: FilePath @required

    output:
        content: String
        token_count: Integer

    constraints:
        - "Великі файли (> 500 рядків) → стиснення або часткове читання"
}
```

### 5.3. FileWrite  {#S_LLMC_TOOL_FWRITE}

```yaml
tool FileWrite {
    description: "Запис або модифікація файлу."

    input:
        path: FilePath @required
        content: String @required
        mode: String = "overwrite"          # "overwrite" | "append" | "patch"

    output:
        success: Boolean
        bytes_written: Integer

    constraints:
        - "Потребує підтвердження користувача (якщо auto_approve = false)"
}
```

### 5.4. ContextManager  {#S_LLMC_TOOL_CTXMGR}

```yaml
tool ContextManager {
    description: "Управління тематичними та проєктними контекстами."

    actions:
        - read_context(path: String) -> String
        - update_context(path: String, content: String) -> Boolean
        - create_context(path: String, template: String) -> Boolean
        - list_contexts(filter_tags: List[String]) -> List[String]

    constraints:
        - "Дотримуватися шаблону контексту (section 7.2 концепції)"
        - "Оновлення тільки якщо importance ≥ 0.5"
}
```

---

## 6. Workflow: обробка одного кроку  {#S_LLMC_WF}

```python
workflow ProcessStep {

    plan handle_user_input(user_input: String):

        # 1. TUI Layer: парсинг введення
        parsed = tui.parse_input(user_input)

        if parsed.is_slash_command:
            return execute_slash_command(parsed.command)

        # 2. Підготовка повідомлення
        message = Message(
            role="user",
            content=parsed.text,
            ts=now()
        )

        # 3. Завантаження @-файлів
        if parsed.file_refs:
            for ref in parsed.file_refs:
                file_content = tool.FileRead(ref)
                message.content += f"\n\n--- {ref} ---\n{file_content}"

        # 4. Збірка контексту
        assembly = execute(AssembleContext, {
            session: current_session,
            current_tags: active_tags,
            pinned: pinned_messages,
            token_budget: ${{CFG:token_budget}}
        })

        # 5. Надсилання до LLM
        try:
            llm_response = call_llm(
                model=${{CFG:default_model}},
                prompt=assembly.to_prompt() + message.content
            )
        except LLMError as e:
            tui.show_error(e.message)
            return

        # 6. Парсинг структурованої відповіді
        parsed_response = parse_structured_response(llm_response)
        message.meta = parsed_response.user_meta
        assistant_msg = Message(
            role="assistant",
            content=parsed_response.response,
            meta=parsed_response.assistant_meta,
            ts=now()
        )

        # 7. Збереження у JSONL
        session_store.append(message)
        session_store.append(assistant_msg)

        # 8. Фонове оновлення контекстів
        if assistant_msg.meta.importance >= 0.6:
            background.update_contexts(
                message=assistant_msg,
                project_context=ProjectContext,
                topic_context=TopicContext
            )

        # 9. Рендеринг у TUI
        tui.render_message(assistant_msg)
        tui.update_status_bar(assembly)

    on_failure:
        action: log_error
        retry: handle_user_input
}
```

---

## 7. Валідація специфікації  {#S_LLMC_VALIDATE}

```yaml
task ValidateSpec {
    check_list:
        - "Чи всі поля моделей мають типи даних? ✓"
        - "Чи визначені відповіді на помилки (on_failure)? ✓ (Shell, Workflow)"
        - "Чи всі Tasks мають input/output/constraints? ✓"
        - "Чи ролі мають чіткі permissions та constraints? ✓"
        - "Чи є специфікація достатньо чіткою для генерації коду? ✓"
        - "Чи використовуються AI-DSL змінні (${{NS:KEY}}) для конфігурації? ✓"
}
```

---

## 8. Структура файлів проєкту  {#S_LLMC_FILES}

```
llmc/
├── config.yaml                     # Глобальна конфігурація (~/.config/llmc/)
├── roles/
│   ├── main_agent.ai.md            # Роль MainAgent
│   ├── code_reviewer.ai.md         # Роль CodeReviewer
│   ├── researcher.ai.md            # Роль Researcher
│   ├── refactorer.ai.md            # Роль Refactorer
│   └── _contexts/                  # Персистентні контексти ролей
│       ├── main_agent.context.md
│       ├── code_reviewer.context.md
│       └── researcher.context.md
├── sessions/
│   ├── 2026-03-18.jsonl            # Сесії (JSONL)
│   └── ...
├── contexts/
│   ├── projects/                   # Проєктні контексти
│   │   └── {project}/
│   │       ├── _state.md
│   │       ├── architecture.md
│   │       └── skills/*.md         # Навички проєкту
│   └── topics/                     # Тематичні контексти
│       └── *.md
└── docs/
    ├── project_concept.md          # Архітектурна концепція
    ├── AI_DSL_concept.md           # Мова AI-DSL
    └── llmc_specification.cs.md    # Ця специфікація
```
