"""Internationalization: EN/RU translations for the Streamlit UI."""

from __future__ import annotations

from collections.abc import Callable

TRANSLATIONS: dict[str, dict[str, str]] = {
    # Global
    "title": {"en": "Supply Chain Knowledge Graph", "ru": "Граф знаний цепочки поставок"},
    "language": {"en": "Language", "ru": "Язык"},
    "load_graph": {"en": "Load Graph", "ru": "Загрузить граф"},
    "load_graph_help": {
        "en": "Generate data, load into Neo4j, create GDS projection",
        "ru": "Сгенерировать данные, загрузить в Neo4j, создать GDS проекцию",
    },
    "loading": {"en": "Loading graph data...", "ru": "Загрузка данных графа..."},
    "graph_loaded": {"en": "Graph loaded successfully!", "ru": "Граф успешно загружен!"},
    "db_not_connected": {
        "en": "Cannot connect to Neo4j. Check connection settings.",
        "ru": "Не удаётся подключиться к Neo4j. Проверьте настройки подключения.",
    },
    # Tabs
    "tab_explorer": {"en": "Explorer", "ru": "Обзор"},
    "tab_routes": {"en": "Routes", "ru": "Маршруты"},
    "tab_risk": {"en": "Risk Analysis", "ru": "Анализ рисков"},
    "tab_simulator": {"en": "Simulator", "ru": "Симулятор"},
    # Explorer
    "network_stats": {"en": "Network Statistics", "ru": "Статистика сети"},
    "graph_visualization": {"en": "Graph Visualization", "ru": "Визуализация графа"},
    "top_suppliers": {"en": "Top-10 Suppliers by Quality", "ru": "Топ-10 поставщиков по качеству"},
    "label": {"en": "Label", "ru": "Метка"},
    "count": {"en": "Count", "ru": "Количество"},
    # Routes
    "source_node": {"en": "Source Node", "ru": "Узел-источник"},
    "target_node": {"en": "Target Node", "ru": "Узел-назначение"},
    "weight": {"en": "Weight Property", "ru": "Свойство веса"},
    "find_route": {"en": "Find Route", "ru": "Найти маршрут"},
    "compare_weights": {"en": "Compare All Weights", "ru": "Сравнить по всем весам"},
    "k_routes": {"en": "K Alternative Routes", "ru": "K альтернативных маршрутов"},
    "no_path_found": {"en": "No path found.", "ru": "Путь не найден."},
    "route_result": {"en": "Route Result", "ru": "Результат маршрута"},
    "trade_off_table": {"en": "Trade-off Comparison", "ru": "Сравнение компромиссов"},
    "nodes_in_path": {"en": "Nodes in path", "ru": "Узлы маршрута"},
    "total_cost": {"en": "Total Cost", "ru": "Общая стоимость"},
    # Risk
    "pagerank_section": {"en": "PageRank: Critical Nodes", "ru": "PageRank: Критические узлы"},
    "betweenness_section": {
        "en": "Betweenness: Bottleneck Nodes",
        "ru": "Betweenness: Узлы-узкие места",
    },
    "spof_section": {
        "en": "Single Points of Failure",
        "ru": "Единые точки отказа",
    },
    "node_name": {"en": "Name", "ru": "Название"},
    "score": {"en": "Score", "ru": "Оценка"},
    "severity": {"en": "Severity", "ru": "Критичность"},
    "stores_disconnected": {"en": "Stores Disconnected", "ru": "Отключённые магазины"},
    # Simulator
    "scenario_type": {"en": "Scenario Type", "ru": "Тип сценария"},
    "remove_node": {"en": "Remove Node", "ru": "Удалить узел"},
    "remove_edge": {"en": "Remove Edge", "ru": "Удалить связь"},
    "modify_weight": {"en": "Modify Weight", "ru": "Изменить вес"},
    "add_node": {"en": "Add Node", "ru": "Добавить узел"},
    "node_name_input": {"en": "Node name", "ru": "Имя узла"},
    "source_id": {"en": "Source node name", "ru": "Имя узла-источника"},
    "target_id": {"en": "Target node name", "ru": "Имя узла-назначения"},
    "rel_type": {"en": "Relationship type", "ru": "Тип связи"},
    "weight_property": {"en": "Weight property", "ru": "Свойство веса"},
    "factor": {"en": "Factor", "ru": "Множитель"},
    "node_label": {"en": "Node label", "ru": "Метка узла"},
    "latitude": {"en": "Latitude", "ru": "Широта"},
    "longitude": {"en": "Longitude", "ru": "Долгота"},
    "capacity": {"en": "Capacity", "ru": "Вместимость"},
    "run_simulation": {"en": "Run Simulation", "ru": "Запустить симуляцию"},
    "compare_scenarios": {"en": "Compare Scenarios", "ru": "Сравнить сценарии"},
    "clear_scenarios": {"en": "Clear All", "ru": "Очистить"},
    "simulation_result": {"en": "Simulation Result", "ru": "Результат симуляции"},
    "baseline": {"en": "Baseline", "ru": "Базовый"},
    "scenario": {"en": "Scenario", "ru": "Сценарий"},
    "delta": {"en": "Delta", "ru": "Разница"},
    "metric": {"en": "Metric", "ru": "Метрика"},
    "saved_scenarios": {"en": "Saved Scenarios", "ru": "Сохранённые сценарии"},
    "no_scenarios": {"en": "No scenarios yet.", "ru": "Сценариев пока нет."},
}


def get_translator(lang: str) -> Callable[[str], str]:
    """Return a translator function ``t(key) -> str`` for the given language."""

    def t(key: str) -> str:
        entry = TRANSLATIONS.get(key)
        if entry is None:
            return key
        return entry.get(lang, entry.get("en", key))

    return t
