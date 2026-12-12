# Task Delivery с сохранением состояния

Только для `tracked` и `verified`. При продолжении начни с состояния текущего
запуска. Для паузы, сбоя и старых версий перейди к соответствующему разделу.
Команды ниже приведены относительно корня установленного навыка.

## Определи режим tracked/verified

- `plan` - исследовать, сохранить и проверить план, затем остановиться без изменения производственного кода.
- `implement` - открыть точный ранее проверенный план, проверить дрейф, реализовать и проверить результат.
- `full` - план, проверка по выбранному профилю, реализация, тесты и итоговая
  проверка в одном вызове без промежуточной паузы для пользовательского
  согласования. Policy-required result review всё равно выполняется до
  завершения.

Если пользователь явно просит сначала обсудить план, выбери `plan`. Если он даёт готовый план или просит продолжить после `plan`, выбери `implement`. Иначе выбери `full`.

## Найди владельца durable плана

Перед `init` прочитай корневой и ближайший `AGENTS.md`, карту документации и существующие соглашения проекта. Если Project Start объявил `coverage.engineering_standard`, runner связывает задачу с точным path/SHA-256: прочитай этот stack-specific guide до плана и реализации. План всегда должен быть Markdown-файлом внутри целевого проекта.

- Сначала используй уже установленный каталог планов: например, `docs/development/plans/active/`, `docs/plans/.../active/` или `.planning/`.
- Передай точный путь через `--plan`.
- Не создавай второй каталог только ради этого навыка.
- Если проект не задаёт владельца и `--plan` не передан, runner использует `docs/tasks/<task-id>/PLAN.md`.

```bash
python3 scripts/task_graph.py init \
  --root <repo> --mode <plan|implement|full> \
  --task-id <id> --title "<название>" \
  --outcome "<наблюдаемый результат>" \
  --plan <relative/path/PLAN.md> --profile <light|standard|complex|critical> \
  --implementation-strategy <auto|root-only|delegated-sequential> \
  [--slice-budget <positive-estimate>]
```

Относительные команды запускай из каталога установленного навыка. После `init` используй абсолютные команды, возвращённые runner.

## Выбери профиль, а не число этапов

Оцени риск по области, обратимости, новизне, внешним контрактам и последствиям ошибки.

- `light` и `standard` подходят для небольших и обычных задач с понятными последствиями. Основной агент выполняет локальные проверки. При действующей общей политике простую инженерную правку дополнительно проверяет один `block_reviewer`. Для правки формулировки или настройки с известным значением достаточно прямой проверки в пределах исключений общей политики.
- `complex` подходит для сложной инженерной задачи. Выбирай `critical`, когда ошибка существенно затрагивает безопасность, данные, деньги или восстановление. При таком объёме или риске план до реализации проверяет `task_plan_reviewer`, а готовый результат принимает другой агент. Смена этапа или навыка не запускает эти проверки повторно.

В графах `3.10.0` и `3.11.0` профили `complex` и `critical` требуют независимого подтверждения плана даже в режиме `plan`. При реализации используй подтверждение точного плана и отдельную проверку результата. Для `critical` опиши покрытие рисков в общей приёмке. Привлекай `task_risk_reviewer` только при наличии конкретного отдельного риска. Уже начатый запуск продолжай по правилам его версии.

Роли, совместимость и порядок работы без общей политики описаны в [матрице профилей](profiles-and-agents.md).

## Один рабочий проход

1. Выполни `git status --short`; все существующие изменения считай пользовательским baseline.
2. Прочитай только относящиеся к задаче инструкции, canonical engineering standard, текущий план и исходный код; для существенной задачи также прочитай документ роли `quality` по правилам входного разбора. Из guide вынеси в план применимые модульные границы, framework patterns, тестовые обязанности и exact quality commands; не копируй весь документ. Для неясной большой кодовой базы допустимы до двух независимых `task_explorer`; для обычной локализации работай сам.
3. Выбери навыки и инструменты по задаче:
   - локальный поиск, LSP/AST и навыки кодовой базы - сначала для внутреннего исследования;
   - `$research` - только для внешних, текущих или смешанных фактов; его агенты входят в общий лимит Task Delivery;
   - MCP discovery выполняй, когда задаче нужны внешние факты, официальная документация библиотек, provider data или живая система; локальная стабильная работа не делает ритуальный обход серверов;
   - provider-specific MCP используй для данных его продукта, Context7 - для официальной документации библиотек, research MCP - для внешнего поиска, Playwright или другой live MCP - для относящейся к acceptance живой системы;
   - для строго локальной задачи запиши `mcp:not-applicable:<reason>`; если релевантный MCP проверен, но не сработал, запиши `mcp:fallback:<reason>` и продолжай подходящим fallback; не выполняй внешнюю запись без полномочий.
   - для внешних фактов запиши источник и проверенный вывод по [договору исследования](control-artifact.md#подтверждение-исследования). Не создавай отдельный запуск Research только для этого поля.
4. Создай или обнови один план. В замороженной части должны быть outcome, основания, ссылка на exact engineering standard или честное `N/A`, применимые правила/команды, acceptance, шаги, тесты, stop conditions и точный `task-delivery:scope`. Не веди гигантский журнал снимков внутри плана. Названный в плане этап не обязан становиться worker slice: read-only baseline, authorization, evidence freeze, integration и final acceptance root выполняет внутри `work`, если независимый worker не даёт отдельной полезной дельты.
5. Сверь план с требованиями. Выполни проверки, обязательные по профилю,
   версии графа и правилам хоста. Без общей политики сверх этих требований
   привлекай проверяющего плана при существенной неопределённости или явном
   запросе. Проверка проходит внутри `work`. В режиме `implement` используй
   действующее подтверждение того же плана. Если область изменилась,
   проверь затронутую часть заново.

Пункты 6–7, `slice-accept`, checkpoint, scope amendment и verifier repair относятся к staged graph `3.4+` runs. Активный `3.3.0` run завершай по его v1 packet и inline root-acceptance contract.

6. Выбери implementation strategy по пользе. `root-only` - default для любого профиля: root может сам выполнить несколько этапов. Просьба «слайсами» означает небольшие проверяемые части, а не обязательный spawn. Только явная просьба делегировать реализацию либо доказанная польза независимого worker выбирает `delegated-sequential`. Каждому исполнителю передай самостоятельное задание и только нужный контекст, в Codex используй `fork_turns="none"`. Перед spawn кратко укажи в dispatch, какой самостоятельный результат оправдывает запуск и передачу контекста; отдельной квитанции этого решения не нужно. Один active write slice; до следующего прими реальный diff и тесты через `slice-accept`. `--slice-budget N` в 3.9 - положительная оценка объёма, а не запрет продолжать после N. Не разбивай одну задачу на новые runs ради счётчика агентов. `plan` не запускает workers; `implement` связывает packet с точным прошлым review; `full` создаёт его после валидного плана. Полный протокол: [implementation-slices.md](implementation-slices.md). `delegated-parallel` остаётся fail-closed без доказанной изоляции worktrees.
7. На каждом slice запускай только быстрые проверки его области. Worker обновляет или добавляет затронутые unit/integration/E2E tests согласно `test_impact`; root повторяет минимум один exact slice check. Дорогие интеграционные и E2E рубежи из `deferred_final_checks` запускай один раз после интеграции всех slices и внеси exact command/purpose в `task.json.tests`. Не утверждай успех по diff или словам агента.
8. В новых `critical` runs укажи, какие риски покрывает общая приёмка. Зови
   `task_risk_reviewer` только на отдельный конкретный риск. Старые critical
   runs сохраняют обязательную дополнительную проверку. Создай `task.json`
   по [control-artifact.md](control-artifact.md).

В `capabilities` запиши ровно один тип MCP-квитанции: `mcp:<server>` для реально использованного MCP, `mcp:fallback:<reason>` после неудачи релевантного сервера либо `mcp:not-applicable:<reason>` для локальной задачи. Нативный web/browser и затем `curl` являются fallback, а не первым выбором при наличии подходящего MCP.

В graph `3.4+` каждый делегированный slice получает только применимые skills, ближайшие инструкции, must-read файлы и уже проверенный MCP/research-контекст. Для новых runs runner автоматически добавляет Project Start engineering standard в `must_read` и связывает packet с его digest; root не должен полагаться на то, что worker догадается о guide по имени. Worker обязан прочитать весь `must_read`, применить required skills и вернуть `capabilities_used`; недоступный skill или недостаточный контекст означает `needs_context`. Root самостоятельно проверяет реальный diff, ownership, соответствие guide и тесты, фиксирует отдельный immutable acceptance до следующего packet. Итоговая delegated delta состоит из union root-accepted paths и явно объявленных `implementation.integration_paths`. Root может выполнить небольшую связующую правку внутри reviewed scope, но обязан назвать её, прогнать относящиеся тесты и не маскировать новый самостоятельный slice. В `task.json` переносится только digest acceptance, а worker report не является доказательством.

В graph `3.4+` после `slice-accept` runner создаёт компактный `context-checkpoint.json`: принятые digests и exact paths, проверенные discoveries, исходный `plan_scope`, deferred checks и следующий objective. `plan_scope` не выдаётся за вычисленный остаток directory scope. Если нужен ещё один slice, сначала выполни `context-rehydrate`; следующий packet будет связан с точным checkpoint SHA-256. Физический host compact можно использовать по ситуации, но он не является частью correctness contract и не нужен после последнего slice.

Публикуй progress только при смене состояния, blocker или появлении значимого нового evidence. Не создавай новый агент, review или artifact во время ожидания. Same-scope successor требует `retry_evidence`; две подряд безуспешные попытки терминальны, даже если общий slice budget больше.

Если runtime evidence обнаружил пропущенный технический путь, не выдумывай токен подтверждения. `scope-amend` разрешён root без человека только для bounded paths, связанных с exact reviewed base, когда outcome, acceptance, публичный контракт, данные, безопасность, внешнее состояние и профиль риска не меняются. Для миграций, secrets, env и CI workflows проверь уже выданные полномочия и относящийся риск. Новое решение нужно только при выходе за них; не запрашивай повторно то же разрешение. Технический scope-amend не расширяет исходные полномочия. Подробный JSON-контракт находится в [implementation-slices.md](implementation-slices.md).

Если профиль, версия графа и фактический риск допускают завершение без узла `verify`, после нужных проверок выполни команду

```bash
python3 scripts/task_graph.py record --run <run-dir> --node work --outcome succeeded
```

При активной policy заверши требуемое по её порогу review: `block_reviewer`
для простого инженерного результата либо whole acceptance для complex engineering /
material risk. Native review не меняет graph identity: используй поддержанный
контроллером путь и receipt, не повышай профиль только ради записи model calls.
Графы `3.10.0` и `3.11.0` принимают `block_reviewer` в `verify` для `light` и `standard`.
В `complex` и `critical` проверку плана записывает `task_plan_reviewer`, а
результат реализации принимает другой `task_result_reviewer` или выбранный по общей политике `deep_reviewer`. Сохраняй
подтверждение уже принятого плана при продолжении той же задачи.

Когда controller-профиль или унаследованная policy требуют поддержанную
final verification receipt:

```bash
python3 scripts/task_graph.py record --run <run-dir> --node work --outcome verify
```

Проверяющий получает точные SHA-256 `task.json`, плана и реализации, пытается опровергнуть результат и возвращает `verification.json`. Корневой агент записывает этот JSON в run-каталог:

```bash
python3 scripts/task_graph.py record --run <run-dir> --node verify --outcome <succeeded|failed>
```

Один `reject` возвращает работу в `work`. Второй `reject` блокирует run: не создавай бесконечный цикл исправлений.
Для delegated graph `3.4+` run после первого reject возьми `verification_repair_work_sha256` из ответа runner, rehydrate latest checkpoint и создай ровно один дополнительный repair slice. Он проходит обычные worker receipt, root acceptance и повторный verify; неуспех этого repair slice блокирует run.

## Переключение между незавершёнными задачами

Незавершённые задачи независимы. Перед явным переключением создай один компактный
checkpoint, не review:

```bash
python3 scripts/task_graph.py suspend --run <run-dir> \
  --reason "<почему переключаемся>" --next-objective "<с чего продолжить>"
python3 scripts/task_graph.py resume --run <run-dir>
```

Checkpoint хранит plan digest, текущий узел, изменённые пути, accepted slices и
следующую цель. При resume перечитай checkpoint, ближайшие проектные документы,
реальный diff и decisive source files. Не пытайся восстановить рассуждения из
истории чата и не требуй закрыть или отревьюить первую задачу перед началом
другой.

При служебной несовместимости после одной попытки:

```bash
python3 scripts/task_graph.py control-degrade --run <run-dir> \
  --reason "<точная несовместимость controller>"
```

Устаревший незавершённый run закрывай только по явному указанию пользователя:

```bash
python3 scripts/task_graph.py retire --run <run-dir> \
  --reason "<почему работа больше не продолжается>" --acknowledge-incomplete
```

`retire` - отдельный неуспешный terminal status. Он сохраняет точные снимки
run/task state, не завершает узлы, не создаёт handoff и не разрешает compaction.

## Паузы и человеческий контроль

Не спрашивай человека о безопасной локальной реализации, формулировке, выборе
теста, derived digest, run partition, mapping этапов к packets или
восстановимом инженерном решении. Если пользователь не зафиксировал точный
byte-level запрет, формулировку «не переписывай план» трактуй как запрет менять
его смысл, acceptance и authority, а не как запрет исправить marker whitespace
или доказанную техническую противоречивость; каждую такую поправку покажи в
handoff. Остановись только когда отсутствуют полномочия либо ответ меняет
продуктовую семантику, публичный контракт, данные, необратимое внешнее действие
или существенный риск.

Запиши вопрос в `task.json` и выполни:

```bash
python3 scripts/task_graph.py record --run <run-dir> --node work --outcome decision
python3 scripts/task_graph.py decide --run <run-dir> --answer "<точный ответ>"
```

Если действительный ответ уже дан в сессии, внеси его через `decide` со ссылкой
на исходное решение. Не проси повторного разрешения или специальной фразы ради
служебных данных; exact release/content/code policies проекта сохраняют силу.

Режим `plan` сам является согласованной остановкой: после `complete` состояние станет `awaiting_implementation`. Режим `full` не добавляет искусственную паузу между планом и кодом.

## Завершение и совместимость

```bash
python3 scripts/task_graph.py complete --run <run-dir>
python3 scripts/task_graph.py status --run <run-dir>
python3 scripts/task_graph.py retry --run <run-dir> --node <work|verify>
```

`complete` повторно проверяет immutable receipts, digest плана, фактическую дельту и тестовую квитанцию. Для `plan` он сохраняет reviewed plan и останавливается. Для `implement/full` он автоматически создаёт совместимый `HANDOFF.md` и закрывает задачу. В `task.json.documentation_impact` укажи `{class: none|factual|semantic, summary: ...}`. Только `factual|semantic` атомарно открывают Project Start maintenance; `none` не создаёт лишнее обязательство.

После успешного `implement/full complete` сохрани plan и handoff на их канонических путях и упакуй только successful terminal run через `<HARNESS_HOME>/agent-graph-runtime/artifact_lifecycle.py compact --root <repo> --run <run-dir>` (дом харнеса: `~/.codex` под Codex, `${CLAUDE_PLUGIN_ROOT}` под плагином Claude Code). `plan` со статусом `awaiting_implementation`, active, blocked, `retired` и unresolved legacy state не упаковывай: runtime сам отклонит их. Pruning остаётся отдельной dry-run-first командой и никогда не запускается hook.

Глобальный hook не является источником истины этого протокола. Не меняй hooks для запуска Task Delivery: checkpoint создаёт и проверяет сам skill. После отдельного внедрения hook может только повторно вызвать `context-rehydrate` на `SessionStart(source=compact)`; изменение hook во время активных задач требует отдельной безопасной активации.

Не редактируй канонические документы Project Start внутри Task Delivery: передай фактическую документационную дельту через handoff. Если реализация доказала устойчивое новое coding rule, команду качества или framework boundary, укажи `documentation_impact=factual|semantic`; одноразовый workaround не превращай в правило.

Состояния schema v2 не мигрируй на месте. Заверши их прежним `task_delivery.py` по [legacy-v2-resume.md](legacy-v2-resume.md). Поддерживаемые graph `3.0.0`-`3.10.0` runs сохраняют exact identity, digest algorithms и обязательства проверки. Новые runs используют `3.11.0`: один scope block входит в hashed plan region, а scope authority повторно сверяется с admission/review/packet и разрешёнными amendments. Черновой `full/plan` scope редактируется до review. Старые runs восстанавливают selection из captured receipts/admission manifest; неоднозначность требует native handoff с сохранением state, без controller PASS. Суммарное число агентов и оценка слайсов в 3.9 не блокируют продолжение; старые лимиты сохраняются. Все новые задачи запускай через `task_graph.py`.

Для явно разрешённой замены незавершённого v3 run (включая неизвестную graph
identity) используй отдельный `restart --run <absolute-run> --reason <reason>
--acknowledge-incomplete`, а не переписывание state. Он сохраняет старые
снимки/план/evidence и создаёт новую full/plan задачу с прежним outcome, scope,
риском и обязательными решениями/repair requirements, без старого PASS.
Pending transfer допускает только повтор точной restart-команды. Неразрешённые
решения, Project Start obligations, symlinks, ownership ambiguity и drift
остаются блокерами; правила и finite native fallback:
[restart.md](restart.md). Обычный compatible resume и v2 runner не
меняются.
