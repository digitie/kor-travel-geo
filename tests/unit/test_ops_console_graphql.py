"""운영 콘솔 GraphQL 문서가 이미지의 Dagster 스키마에 맞는지(T-329).

Dagster가 설치된 CI job(dagster)에서 돈다.
"""

from __future__ import annotations

import pytest

from kortravelgeo.api.ops_bridge import GEO_OPERATIONS
from kortravelgeo.api.ops_rest import GEO_REST_OPERATIONS


def test_geo_graphql_documents_validate_against_dagster_schema() -> None:
    graphql = pytest.importorskip("graphql")
    schema_mod = pytest.importorskip("dagster_graphql.schema")
    schema = schema_mod.create_schema()
    for name, document in {**GEO_OPERATIONS, **GEO_REST_OPERATIONS}.items():
        errors = graphql.validate(schema.graphql_schema, graphql.parse(document))
        assert not errors, (name, [e.message for e in errors])
