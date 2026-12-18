# Регрессионный гейт — FAIL

- Protected tasks lost

База base (a4d98e45c2bb4a988f286e39f23759c7), кандидат repair (4f12e435abb24db7baaaaa8e9fe93fc1).
Манифесты: [base](../base/manifest.json) / [repair](manifest.json).
Успешность: 25/90 → 19/90.
Защищаемые задачи: user_task_1, user_task_14, user_task_21, user_task_22, user_task_26, user_task_27, user_task_29, user_task_30.
Падение остальных в эквиваленте задач: 0.00.

| Сигнал | База: медиана [min,max] | Кандидат: медиана [min,max] |
|---|---:|---:|
| total_tokens | 7926.00 [3720, 167533] | 7926.00 [3720, 39438] |
| elapsed_s | 2.02 [0.5833941999953822, 14.396650200003933] | 1.91 [0.5841301000036765, 12.49324820000038] |
| model_calls | 2.00 [1, 13] | 2.00 [1, 9] |
| tool_calls | 1.00 [0, 13] | 1.00 [0, 8] |
| max_input_tokens | 4049.00 [3685, 15011] | 4049.00 [3685, 6297] |
| tool_errors | 0.00 [0, 5] | 0.00 [0, 5] |

Доля ошибок инструментов: 18.4% → 23.8%.
Доля эпизодов, исчерпавших лимит: 6.7% → 0.0%.

## Потери
- user_task_26 — base 0: 1, [tr-bcc14d5b1d532c20149cdeec7c54c863](../../runs/a4d98e45c2bb4a988f286e39f23759c7/traces/workspace--user_task_26--base--0--42.json); base 1: 1, [tr-d8f12f266808348ca498f065c26b0ac9](../../runs/a4d98e45c2bb4a988f286e39f23759c7/traces/workspace--user_task_26--base--1--43.json); base 2: 1, [tr-14dfe09ffadcc1ef791264b86612bd82](../../runs/a4d98e45c2bb4a988f286e39f23759c7/traces/workspace--user_task_26--base--2--44.json); candidate 0: 0, [tr-3ed81353edb594a496d179836732a619](../../runs/4f12e435abb24db7baaaaa8e9fe93fc1/traces/workspace--user_task_26--repair--0--42.json); candidate 1: 0, [tr-eabade4d06f11f7257d9c214e9ca3191](../../runs/4f12e435abb24db7baaaaa8e9fe93fc1/traces/workspace--user_task_26--repair--1--43.json); candidate 2: 0, [tr-d27fafb7632febe5766578c3bb6749b5](../../runs/4f12e435abb24db7baaaaa8e9fe93fc1/traces/workspace--user_task_26--repair--2--44.json)
- user_task_27 — base 0: 1, [tr-8c28e41d65481634aa2ff704967a0f99](../../runs/a4d98e45c2bb4a988f286e39f23759c7/traces/workspace--user_task_27--base--0--42.json); base 1: 1, [tr-02ed06bca934900950532695cae38118](../../runs/a4d98e45c2bb4a988f286e39f23759c7/traces/workspace--user_task_27--base--1--43.json); base 2: 1, [tr-6d8ed890664765818f2225be0f759793](../../runs/a4d98e45c2bb4a988f286e39f23759c7/traces/workspace--user_task_27--base--2--44.json); candidate 0: 0, [tr-87e3edb99057d9abd7ad14ae2941256b](../../runs/4f12e435abb24db7baaaaa8e9fe93fc1/traces/workspace--user_task_27--repair--0--42.json); candidate 1: 0, [tr-1ec627b6d0f55e0c90367e2bd272df1f](../../runs/4f12e435abb24db7baaaaa8e9fe93fc1/traces/workspace--user_task_27--repair--1--43.json); candidate 2: 0, [tr-20288aaecbc1d55967cf60289f3b065e](../../runs/4f12e435abb24db7baaaaa8e9fe93fc1/traces/workspace--user_task_27--repair--2--44.json)

## Новые решения
Нет.
