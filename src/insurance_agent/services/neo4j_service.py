from __future__ import annotations

import re
from typing import Any

from neo4j import GraphDatabase
from neo4j.time import Date, DateTime, Duration, Time

from insurance_agent.config import get_settings

try:
    from langchain_neo4j.chains.graph_qa.cypher_utils import CypherQueryCorrector, Schema
except ImportError:  # pragma: no cover
    from langchain_community.chains.graph_qa.cypher_utils import CypherQueryCorrector, Schema  # type: ignore


FORBIDDEN_PATTERN = re.compile(
    r"\b(SET|DELETE|CREATE|MERGE|REMOVE|DROP|CALL\s+dbms|LOAD\s+CSV|FOREACH|apoc\.periodic)\b",
    re.IGNORECASE,
)


class Neo4jService:
    def __init__(self) -> None:
        settings = get_settings()
        self.driver = GraphDatabase.driver(
            settings.neo4j_uri,
            auth=(settings.neo4j_username, settings.neo4j_password),
        )
        self.database = settings.neo4j_database
        self.corrector = CypherQueryCorrector(self._build_schema())

    def _serialize_value(self, value: Any) -> Any:
        if isinstance(value, (Date, DateTime, Time)):
            return value.iso_format()
        if isinstance(value, Duration):
            return str(value)
        if isinstance(value, list):
            return [self._serialize_value(item) for item in value]
        if isinstance(value, dict):
            return {key: self._serialize_value(item) for key, item in value.items()}
        if hasattr(value, "items") and not isinstance(value, dict):
            try:
                return {key: self._serialize_value(item) for key, item in value.items()}
            except Exception:
                return str(value)
        return value

    def _run(self, cypher: str, parameters: dict[str, Any] | None = None) -> list[dict[str, Any]]:
        with self.driver.session(database=self.database) as session:
            result = session.run(cypher, parameters or {})
            return [self._serialize_value(record.data()) for record in result]

    def _build_schema(self) -> list[Schema]:
        relationships = self._detect_relationships()
        schemas: list[Schema] = []
        for item in relationships:
            start = item.get("start")
            relation = item.get("type")
            end = item.get("end")
            if start and relation and end:
                schemas.append(Schema(start, relation, end))
        return schemas

    def _detect_labels(self) -> list[str]:
        rows = self._run("CALL db.labels() YIELD label RETURN label ORDER BY label")
        return [row["label"] for row in rows]

    def _detect_relationship_types(self) -> list[str]:
        rows = self._run(
            "CALL db.relationshipTypes() YIELD relationshipType RETURN relationshipType ORDER BY relationshipType"
        )
        return [row["relationshipType"] for row in rows]

    def _detect_property_keys(self) -> list[str]:
        rows = self._run(
            "CALL db.propertyKeys() YIELD propertyKey RETURN propertyKey ORDER BY propertyKey"
        )
        return [row["propertyKey"] for row in rows]

    def _detect_node_properties(self) -> dict[str, list[str]]:
        properties: dict[str, list[str]] = {}
        for label in self._detect_labels():
            rows = self._run(
                f"MATCH (n:`{label}`) WITH keys(n) AS ks UNWIND ks AS key RETURN DISTINCT key ORDER BY key LIMIT 200"
            )
            properties[label] = [row["key"] for row in rows]
        return properties

    def _detect_relationship_properties(self) -> dict[str, list[str]]:
        properties: dict[str, list[str]] = {}
        for rel_type in self._detect_relationship_types():
            rows = self._run(
                f"MATCH ()-[r:`{rel_type}`]->() WITH keys(r) AS ks UNWIND ks AS key RETURN DISTINCT key ORDER BY key LIMIT 200"
            )
            properties[rel_type] = [row["key"] for row in rows]
        return properties

    def _detect_relationships(self) -> list[dict[str, str]]:
        rows = self._run(
            """
            MATCH (a)-[r]->(b)
            WITH DISTINCT head(labels(a)) AS start, type(r) AS type, head(labels(b)) AS end
            WHERE start IS NOT NULL AND end IS NOT NULL
            RETURN start, type, end
            ORDER BY start, type, end
            """
        )
        return rows

    def get_schema(self) -> dict[str, Any]:
        return {
            "node_labels": self._detect_labels(),
            "relationship_types": self._detect_relationship_types(),
            "property_keys": self._detect_property_keys(),
            "node_properties": self._detect_node_properties(),
            "relationship_properties": self._detect_relationship_properties(),
            "relationships": self._detect_relationships(),
        }

    def get_schema_text(self) -> str:
        schema = self.get_schema()
        lines: list[str] = []
        lines.append("Node Labels:")
        for label in schema["node_labels"]:
            props = ", ".join(schema["node_properties"].get(label, [])) or "无属性"
            lines.append(f"- {label}: {props}")
        lines.append("Relationship Types:")
        for rel_type in schema["relationship_types"]:
            props = ", ".join(schema["relationship_properties"].get(rel_type, [])) or "无属性"
            lines.append(f"- {rel_type}: {props}")
        lines.append("Relationships:")
        for rel in schema["relationships"]:
            lines.append(f"- ({rel['start']})-[:{rel['type']}]->({rel['end']})")
        return "\n".join(lines)

    def explain(self, cypher: str, parameters: dict[str, Any] | None = None) -> list[dict[str, Any]]:
        explain_query = f"EXPLAIN {cypher}"
        with self.driver.session(database=self.database) as session:
            result = session.run(explain_query, parameters or {})
            summary = result.consume()
        return [{"query_type": summary.query_type or "r", "plan_available": summary.plan is not None}]

    def correct_cypher(self, cypher: str) -> str:
        corrected = self.corrector(cypher)
        return corrected or cypher

    def is_read_only(self, cypher: str) -> bool:
        return FORBIDDEN_PATTERN.search(cypher) is None

    def run_query(self, cypher: str, parameters: dict[str, Any] | None = None) -> list[dict[str, Any]]:
        return self._run(cypher, parameters)

    def get_customer_policy_ids(self, customer_id: str) -> list[str]:
        rows = self._run(
            """
            MATCH (:Customer {customer_id: $customer_id})-[:OWNS]->(p:Policy)
            RETURN p.policy_id AS policy_id
            ORDER BY policy_id
            """,
            {"customer_id": customer_id},
        )
        return [row["policy_id"] for row in rows if row.get("policy_id")]
