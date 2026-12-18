# ЛР7. Регрессия и наблюдаемость

Сервер и Python-окружение те же, что в ЛР4. Из каталога lb7 запустите:

    ..\lb4\.venv\Scripts\python.exe checks.py
    ..\lb4\.venv\Scripts\python.exe eval.py --version dev
    ..\lb4\.venv\Scripts\python.exe eval.py --version base --runs 3
    ..\lb4\.venv\Scripts\python.exe eval.py --version aa --runs 3
    ..\lb4\.venv\Scripts\python.exe eval.py --version candidate --runs 3
    ..\lb4\.venv\Scripts\python.exe eval.py --version repair --runs 3
    ..\lb4\.venv\Scripts\python.exe gate.py eval/base/summary.json eval/candidate/summary.json --report eval/candidate/gate_report.md

Сводки и манифесты Git-отслеживаемые, полный MLflow и результаты сохранены в артефактах. После каждой финальной оценки закоммитьте сводку перед следующей. При продолжении прерванного запуска используйте исходный коммит и --resume. Трейсы можно смотреть локально через MLflow UI с backend-store-uri sqlite:///mlflow/mlflow.db. CI выполняет проверки без GPU и gate.py; при FAIL или ERROR возвращается код 1.

Тот же job запускается локально: python ci.py eval/base/summary.json eval/candidate/summary.json --report gate_report.md. Для отрицательного контроля используются .local/negative_base.json и .local/negative_candidate.json, созданные проверками без модели.
