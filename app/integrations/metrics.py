from typing import Protocol

from prometheus_client import Counter


class BaseMetricsRecorder(Protocol):
    """Интерфейс записи метрик"""

    def increment(self, name: str) -> None: ...


"""TODO: Добавить реализацию класса для инкремента метрик"""


class MetricsRecorder(BaseMetricsRecorder):
    _metrics = {
        "legal_entities_requests_total": Counter(
            "legal_entities_requests_total", "Кол-во запросов к юр лицам"
        ),
        "bank_accounts_requests_total": Counter(
            "bank_accounts_requests_total", "Кол-во запросов к банковским счетам"
        ),
    }

    def increment(self, name: str) -> None:
        metrics_for_increment = self._metrics.get(name)
        if metrics_for_increment is not None:
            metrics_for_increment.inc()
