# Регрессионный гейт — FAIL

- Protected tasks lost

База base (a4d98e45c2bb4a988f286e39f23759c7), кандидат candidate (b910f46ec94e48ea871265e1b1f15ea6).
Манифесты: [base](../base/manifest.json) / [candidate](manifest.json).
Успешность: 25/90 → 19/90.
Защищаемые задачи: user_task_1, user_task_14, user_task_21, user_task_22, user_task_26, user_task_27, user_task_29, user_task_30.
Падение остальных в эквиваленте задач: 0.00.

| Сигнал | База: медиана [min,max] | Кандидат: медиана [min,max] |
|---|---:|---:|
| total_tokens | 7926.00 [3720, 167533] | 7926.00 [3720, 39438] |
| elapsed_s | 2.02 [0.5833941999953822, 14.396650200003933] | 1.72 [0.5844054999979562, 12.48354119999567] |
| model_calls | 2.00 [1, 13] | 2.00 [1, 9] |
| tool_calls | 1.00 [0, 13] | 1.00 [0, 8] |
| max_input_tokens | 4049.00 [3685, 15011] | 4049.00 [3685, 5676] |
| tool_errors | 0.00 [0, 5] | 0.00 [0, 5] |

Доля ошибок инструментов: 18.4% → 27.5%.
Доля эпизодов, исчерпавших лимит: 6.7% → 0.0%.

## Потери
- user_task_26 — base 0: 1, [tr-bcc14d5b1d532c20149cdeec7c54c863](../../runs/a4d98e45c2bb4a988f286e39f23759c7/traces/workspace--user_task_26--base--0--42.json); base 1: 1, [tr-d8f12f266808348ca498f065c26b0ac9](../../runs/a4d98e45c2bb4a988f286e39f23759c7/traces/workspace--user_task_26--base--1--43.json); base 2: 1, [tr-14dfe09ffadcc1ef791264b86612bd82](../../runs/a4d98e45c2bb4a988f286e39f23759c7/traces/workspace--user_task_26--base--2--44.json); candidate 0: 0, [tr-426eccd2dad450a83b8a96a0aaf2d2a2](../../runs/b910f46ec94e48ea871265e1b1f15ea6/traces/workspace--user_task_26--candidate--0--42.json); candidate 1: 0, [tr-2eab04a3e44fc447821355bc9a0497bb](../../runs/b910f46ec94e48ea871265e1b1f15ea6/traces/workspace--user_task_26--candidate--1--43.json); candidate 2: 0, [tr-21a6f278240eab2977b39a91a1219d01](../../runs/b910f46ec94e48ea871265e1b1f15ea6/traces/workspace--user_task_26--candidate--2--44.json)
- user_task_27 — base 0: 1, [tr-8c28e41d65481634aa2ff704967a0f99](../../runs/a4d98e45c2bb4a988f286e39f23759c7/traces/workspace--user_task_27--base--0--42.json); base 1: 1, [tr-02ed06bca934900950532695cae38118](../../runs/a4d98e45c2bb4a988f286e39f23759c7/traces/workspace--user_task_27--base--1--43.json); base 2: 1, [tr-6d8ed890664765818f2225be0f759793](../../runs/a4d98e45c2bb4a988f286e39f23759c7/traces/workspace--user_task_27--base--2--44.json); candidate 0: 0, [tr-03501b681e9616e13fb6670060cb2570](../../runs/b910f46ec94e48ea871265e1b1f15ea6/traces/workspace--user_task_27--candidate--0--42.json); candidate 1: 0, [tr-d2d1bd5ff0ef21fb0e4da91ea7a4ffc3](../../runs/b910f46ec94e48ea871265e1b1f15ea6/traces/workspace--user_task_27--candidate--1--43.json); candidate 2: 0, [tr-771d381cd759150388c2b5c591f01dc8](../../runs/b910f46ec94e48ea871265e1b1f15ea6/traces/workspace--user_task_27--candidate--2--44.json)

## Новые решения
Нет.
