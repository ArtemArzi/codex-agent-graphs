# Implementation slices

Этот протокол живёт внутри одного узла `work`. Он добавляет проверяемые handoff-границы, но не превращает Task Delivery в длинный граф.

При активной policy whole-plan/whole-result acceptance требуется только по
глобальному complex-engineering/material-risk порогу. Simple engineering получает
одно итоговое `block_reviewer`; ordinary non-engineering reviews также auxiliary.
Packet/receipt requirements существующего controller сохраняются: при их
несовместимости с текущим выбором роли применяй Controller compatibility из SKILL.md,
сохрани фактическую роль проверяющего и не создавай фиктивный whole-plan PASS. `root-acceptance` подтверждает
slice provenance и не является independent acceptance. Focused checks могут
идти рядом с acceptor над тем же кандидатом; их findings нужно завершить и
сверить с исходниками до PASS. В skill-only/quick это операции внутри `work`,
не причина инициализировать controller. Без policy self/risk-based defaults
ниже сохраняются для legacy routes.

Ниже описан v2 slice contract для graph `3.4+` runs. Активный `3.3.0` run сохраняет v1 packet/receipt и inline root acceptance без `slice-accept`, checkpoint, scope amendment и verifier-repair команд.

## Стратегии и режимы

- `root-only` — `light`, маленькая или тесно связанная реализация; slice artifacts отсутствуют.
- `delegated-sequential` — один активный write slice после полезного самостоятельного назначения. В graph 3.9 `--slice-budget N` задаёт положительную оценку числа частей (default 2), но не ограничивает принятые последовательные slices. Условный verifier repair по-прежнему получает один отдельный packet после REJECT. Активные 3.8 и более старые runs сохраняют прежние границы.
- `delegated-parallel` — fail-closed, пока нет доказанной изоляции отдельных worktrees.

Plan phase и worker slice — разные сущности. Read-only authorization,
baseline/evidence freeze, controller bookkeeping, integration и final
acceptance root выполняет внутри `work`, если отдельный worker не создаёт
независимую реализационную дельту. Не расходуй worker budget и не создавай
фиктивный packet только потому, что в плане раздел назван «слайсом».

Graph 3.9 не требует нового run ради накопленного числа агентов. Продолжай только полезные независимые части в той же области, соблюдая ограничения одновременной работы и хоста. Если делегирование недоступно, продолжай локальную работу; незавершённые доказательства независимости обозначай явно. Не создавай поддельную worker-квитанцию и не принимай свой результат от имени другого агента.

`plan` не запускает workers. `implement` переиспользует exact review сохранённого плана. `full` создаёт packet после текущего plan review. Просьба работать слайсами допускает root-only этапы. `--implementation-strategy delegated-sequential` означает явный выбор делегирования и требует хотя бы одной принятой worker-дельты; при недоступности worker используй честный degraded handoff вместо ложного выполнения этой части запроса.

## Короткий цикл

Для каждого успешного slice:

`slice-create → task_worker → slice-record → root diff/test review → slice-accept`

Если нужен следующий slice:

`context-rehydrate → slice-create`

После последнего slice root запускает union дорогих final checks и формирует один `task.json`. Физический compact сессии опционален: controller checkpoint, а не память чата, является переходным контрактом.

## Slice packet v2

Root создаёт draft в run-каталоге или `/tmp` и выполняет:

```bash
python3 scripts/task_graph.py slice-create --run <run-dir> --packet <draft.json>
```

```json
{
  "schema_version": 2,
  "slice_id": "implementation-api",
  "strategy": "delegated-sequential",
    "plan_review": {"mode": "independent", "receipt": "/root/task_plan_review"},
  "objective": "Наблюдаемый результат слайса.",
  "owned_paths": ["src/api/", "tests/api/"],
  "excluded_paths": ["src/schema/"],
  "must_read": ["AGENTS.md", "docs/architecture/ENGINEERING.md", "docs/architecture.md", "src/api/contract.ts"],
  "known_facts": [{"fact": "Проверенный факт.", "source": "src/api/contract.ts"}],
  "stop_questions": ["Остановиться, если требуется изменить общий schema contract."],
  "acceptance": ["Наблюдаемая проверка проходит."],
  "test_impact": [
    {"level": "unit", "action": "update", "paths": ["tests/api/index.test.ts"], "reason": "Изменено unit-поведение."},
    {"level": "integration", "action": "reuse", "paths": ["tests/api/contract.test.ts"], "reason": "Контракт уже покрыт."},
    {"level": "e2e", "action": "not-applicable", "paths": [], "reason": "User journey не меняется."}
  ],
  "slice_checks": [{"command": "npm test -- api-unit", "purpose": "Быстрый контракт API"}],
  "deferred_final_checks": [{"command": "npm run e2e -- api-flow", "purpose": "Интегрированный API flow"}],
  "capability_context": {
    "skills": [{"name": "coding-standards", "reason": "Применить правила стека.", "required": true}],
    "mcp": [{"receipt": "mcp:context7", "mode": "provided", "purpose": "Использовать уже проверенную документацию."}]
  },
  "supersedes": null,
  "retry_evidence": null,
  "repair_for_work_sha256": null
}
```

`test_impact` обязан классифицировать unit, integration и E2E как `reuse`, `update`, `add` или `not-applicable`. Для `update/add` test path входит в ownership и должен реально измениться. Runner добавляет canonical `check_id = SHA-256(command + purpose)`, plan/baseline digests, hashes `must_read`, предыдущий checkpoint digest и timestamp. Если Task Delivery init связал run с Project Start engineering standard, runner сам добавляет его exact path в `must_read` и packet; удалить или подменить этот контекст draft-ом нельзя.

`retry_evidence` отсутствует у обычного slice. Successor после
`needs_context|blocked` обязан назвать новое проверенное evidence или новый
дискриминирующий check; одна лишь переформулировка objective не допускается.

Передай fresh worker только canonical packet path, packet SHA-256 и ближайшие инструкции. Worker полностью читает максимум три required skills и использует переданный MCP/research context; вся история root-сессии ему не нужна.

## Архитектурный контекст исполнителя

Root явно добавляет в must_read применимые foundation/engineering/codebase
документы и ближайшие AGENTS.md; в known_facts указывает разделы и ограничения,
в acceptance и checks — способы обнаружить нарушение. Автоматически добавленный
engineering standard не заменяет остальные документы. Для native делегирования
без packet передай этот же компактный контекст в задании.

Worker читает применимые документы до первой правки, называет относящиеся к его
участку ограничения в отчёте и сообщает о конфликте. Отсутствие существенного
контекста означает needs_context; нельзя молча заменить его общим паттерном.
Root проверяет фактический diff против исходных архитектурных решений и плана,
а не принимает заявление «правила соблюдены» за доказательство. Изменившиеся
governing documents требуют повторной оценки плана и актуализации контекста
до зависимой реализации, включая работу после compact/resume.

## Worker receipt v2

```bash
python3 scripts/task_graph.py slice-record \
  --run <run-dir> --slice-id <slice-id> --receipt <worker-receipt.json>
```

```json
{
  "schema_version": 2,
  "slice_id": "implementation-api",
  "packet_sha256": "64 hex",
  "worker_receipt": "/root/task_worker_api",
  "status": "done",
  "summary": "Что сделано.",
  "changed_paths": ["src/api/index.ts", "tests/api/index.test.ts"],
  "tests": [{"command": "npm test -- api-unit", "purpose": "Быстрый контракт API", "exit_code": 0, "status": "passed"}],
  "test_changes": [
    {"level": "unit", "action": "update", "paths": ["tests/api/index.test.ts"]},
    {"level": "integration", "action": "reuse", "paths": ["tests/api/contract.test.ts"]},
    {"level": "e2e", "action": "not-applicable", "paths": []}
  ],
  "deferred_final_checks": [{"command": "npm run e2e -- api-flow", "purpose": "Интегрированный API flow"}],
  "artifacts": [],
  "capabilities_used": [{"kind": "skill", "name": "coding-standards", "status": "applied", "evidence": "Как skill повлиял на реализацию."}],
  "concerns": [],
  "residual_risks": [],
  "discoveries": [{"fact": "Новый проверенный факт.", "source": "src/api/index.ts"}],
  "context_request": null,
  "blocker": null
}
```

`done|done_with_concerns` требуют все `slice_checks` зелёными, exact test-impact report и неизменный список deferred checks. Worker не обязан поднимать весь стенд на каждом slice и не имеет права помечать deferred E2E как выполненный. До первой правки worker сохраняет обратимый patch или private pre-edit copy только своей owned delta. Перед `needs_context|blocked` он откатывает только собственные edits к exact slice baseline, не использует broad git restore и не оставляет непринятую дельту. Controller проверяет это по manifest и fail-closed останавливает receipt при остаточных или параллельных изменениях; provenance он не угадывает и файлы автоматически не перезаписывает.

## Root acceptance и checkpoint

Root читает фактический diff, проверяет ownership, применимые правила engineering standard и соседние контракты, повторяет минимум один exact `slice_check` и создаёт draft:

```json
{
  "schema_version": 1,
  "slice_id": "implementation-api",
  "packet_sha256": "64 hex",
  "receipt_sha256": "64 hex",
  "verdict": "accepted",
  "verified_changed_paths": ["src/api/index.ts", "tests/api/index.test.ts"],
  "tests": [{"command": "npm test -- api-unit", "purpose": "Быстрый контракт API", "exit_code": 0, "status": "passed"}],
  "verified_discoveries": [],
  "concerns_resolution": [],
  "next_objective": "Интегрировать следующий bounded slice или перейти к final checks."
}
```

```bash
python3 scripts/task_graph.py slice-accept \
  --run <run-dir> --slice-id <slice-id> --acceptance <acceptance.json>
```

Runner сохраняет immutable `root-acceptance.json` и обновляет `context-checkpoint.json`. Следующий packet запрещён, пока успешный worker receipt не принят root. В `task.json.implementation.slices` root переносит только `slice_id`, `packet_sha256`, `receipt_sha256` и `acceptance_sha256`; controller сам перечитывает canonical acceptance. Для graph 3.4-3.6 final changed paths равны union accepted path provenance. Для graph 3.7+ к этому union можно добавить явный implementation.integration_paths: только небольшие root-owned связующие правки внутри reviewed scope, без дублирования slice paths, с task-level passing tests.

Если нужен следующий slice:

```bash
python3 scripts/task_graph.py context-rehydrate --run <run-dir>
```

Команда проверяет checkpoint identity и возвращает accepted slices, проверенные discoveries, исходный `plan_scope`, exact accepted paths, deferred checks и next objective. `plan_scope` не изображает вычисленный остаток для directory scope: следующий objective определяет root. Следующий packet получает exact checkpoint SHA-256. После последнего slice rehydrate не требуется.

## Final tests

Worker запускает быстрые проверки только своей области. Root после интеграции всех slices запускает deduplicated union `deferred_final_checks`, включая существующие, обновлённые или новые E2E tests, которые покрывают изменённый flow. Каждый exact command/purpose должен появиться зелёным в `task.json.tests`; иначе work не завершится.

## Repair после verifier reject

Reject не открывает новый этап графа: controller возвращает тот же узел `work` и публикует `verification_repair_work_sha256` в `ready/status`. Для delegated run последовательность одна:

`verify reject → context-rehydrate → slice-create(repair_for_work_sha256) → task_worker → slice-record → slice-accept → новый task.json → verify`

Repair packet связан с exact отклонённым `task.json`, использует тот же reviewed plan/scope и является единственным дополнительным worker packet сверх normal slice budget. Несовпадающий SHA-256, второй repair packet или `needs_context|blocked` от repair worker блокируют run; скрытый root bypass запрещён. Две подряд безуспешные same-scope попытки также явно блокируют run, даже если явный общий budget больше.

## Safe scope amendment

Если реальный trace доказал пропущенный технический owner, а активный packet завершился `needs_context|blocked`, root может подготовить:

```json
{
  "schema_version": 1,
  "authority": "root-technical",
    "plan_review_receipt": "/root/task_plan_review",
  "added_paths": ["src/api/adapter.ts"],
  "evidence_paths": ["src/api/contract.ts"],
  "reason": "Trace доказал обязательный implementation owner.",
  "impacts": {
    "outcome_changed": false,
    "acceptance_changed": false,
    "public_contract_changed": false,
    "data_or_security_changed": false,
    "external_state_changed": false,
    "risk_profile_changed": false
  }
}
```

```bash
python3 scripts/task_graph.py scope-amend --run <run-dir> --amendment <amendment.json>
```

Runner связывает amendment с exact reviewed base, добавляет максимум два безопасных пути набора, создаёт ordered digest receipt и сохраняет review через эту цепочку. Изменение семантики, acceptance, публичного контракта, данных, безопасности, внешнего состояния, риска, migrations, secrets, env или CI workflow не является technical amendment: требуется решение пользователя и новый review. Никакого «разреши случайный hash» в контракте нет.

## Повтор и durable facts

Для same-scope correction после первого `needs_context|blocked` создай второй
normal packet с новым `slice_id`, exact `supersedes` и содержательным
`retry_evidence`; policy-required repair возвращается тому же reviewer. Новый
substantive scope получает fresh assignment и fresh review. Второй неуспешный
packet в этой цепочке является явной терминальной остановкой. Root переносит в
checkpoint только проверенные discoveries. Durable факт попадает в каноническую
документацию только через `HANDOFF → Project Start maintenance`, когда
`documentation_impact.class` равен `factual` или `semantic`.
