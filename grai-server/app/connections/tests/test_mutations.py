import uuid
from pathlib import Path

import pytest
from conftest import (
    generate_connection,
    generate_connection_name,
    generate_connector,
    generate_source,
    generate_workspace,
)
from django.core.files.uploadedfile import SimpleUploadedFile
from django_multitenant.utils import set_current_tenant

from api.schema import schema
from connections.models import Connection, ConnectorSlugs, Run, RunFile
from connections.tasks import process_run


@pytest.mark.asyncio
@pytest.mark.django_db
async def test_create_connection(test_context):
    context, organisation, workspace, user, membership = test_context

    connector = await generate_connector()

    mutation = """
        mutation CreateConnection($workspaceId: ID!, $connectorId: ID!, $namespace: String!, $name: String!, $metadata: JSON!, $secrets: JSON, $schedules: JSON, $is_active: Boolean, $sourceName: String!) {
            createConnection(workspaceId: $workspaceId, connectorId: $connectorId, namespace: $namespace, name: $name, metadata: $metadata, secrets: $secrets, schedules: $schedules, is_active: $is_active, sourceName: $sourceName) {
                id
                name
            }
        }
    """

    name = generate_connection_name()

    result = await schema.execute(
        mutation,
        variable_values={
            "workspaceId": str(workspace.id),
            "connectorId": str(connector.id),
            "namespace": "default",
            "name": name,
            "metadata": {},
            "secrets": None,
            "schedules": None,
            "is_active": False,
            "sourceName": "test",
        },
        context_value=context,
    )

    assert result.errors is None
    assert result.data["createConnection"]["id"] != None
    assert result.data["createConnection"]["name"] == name


@pytest.mark.django_db
async def test_create_connection_no_membership(test_context):
    context, organisation, workspace, user, membership = test_context

    workspace2 = await generate_workspace(organisation)

    connector = await generate_connector()

    mutation = """
        mutation CreateConnection($workspaceId: ID!, $connectorId: ID!, $namespace: String!, $name: String!, $metadata: JSON!, $secrets: JSON, $schedules: JSON, $is_active: Boolean, $sourceName: String!) {
            createConnection(workspaceId: $workspaceId, connectorId: $connectorId, namespace: $namespace, name: $name, metadata: $metadata, secrets: $secrets, schedules: $schedules, is_active: $is_active, sourceName: $sourceName) {
                id
                name
            }
        }
    """

    result = await schema.execute(
        mutation,
        variable_values={
            "workspaceId": str(workspace2.id),
            "connectorId": str(connector.id),
            "namespace": "default",
            "name": generate_connection_name(),
            "metadata": {},
            "secrets": None,
            "schedules": None,
            "is_active": False,
            "sourceName": "test",
        },
        context_value=context,
    )

    assert (
        str(result.errors)
        == """[GraphQLError("Can\'t find workspace", locations=[SourceLocation(line=3, column=13)], path=[\'createConnection\'])]"""
    )
    assert result.data is None


@pytest.mark.asyncio
@pytest.mark.django_db
async def test_create_connection_no_source(test_context):
    context, organisation, workspace, user, membership = test_context

    connector = await generate_connector()

    mutation = """
        mutation CreateConnection($workspaceId: ID!, $connectorId: ID!, $namespace: String!, $name: String!, $metadata: JSON!, $secrets: JSON, $schedules: JSON, $is_active: Boolean) {
            createConnection(workspaceId: $workspaceId, connectorId: $connectorId, namespace: $namespace, name: $name, metadata: $metadata, secrets: $secrets, schedules: $schedules, is_active: $is_active) {
                id
                name
            }
        }
    """

    name = generate_connection_name()

    result = await schema.execute(
        mutation,
        variable_values={
            "workspaceId": str(workspace.id),
            "connectorId": str(connector.id),
            "namespace": "default",
            "name": name,
            "metadata": {},
            "secrets": None,
            "schedules": None,
            "is_active": False,
        },
        context_value=context,
    )

    assert (
        str(result.errors)
        == """[GraphQLError('Must provide either sourceId or sourceName', locations=[SourceLocation(line=3, column=13)], path=['createConnection'])]"""
    )
    assert result.data is None


@pytest.mark.asyncio
@pytest.mark.django_db
async def test_create_connection_source_id(test_context, test_source):
    context, organisation, workspace, user, membership = test_context

    connector = await generate_connector()

    mutation = """
        mutation CreateConnection($workspaceId: ID!, $connectorId: ID!, $namespace: String!, $name: String!, $metadata: JSON!, $secrets: JSON, $schedules: JSON, $is_active: Boolean, $sourceId: ID!) {
            createConnection(workspaceId: $workspaceId, connectorId: $connectorId, namespace: $namespace, name: $name, metadata: $metadata, secrets: $secrets, schedules: $schedules, is_active: $is_active, sourceId: $sourceId) {
                id
                name
            }
        }
    """

    name = generate_connection_name()

    result = await schema.execute(
        mutation,
        variable_values={
            "workspaceId": str(workspace.id),
            "connectorId": str(connector.id),
            "namespace": "default",
            "name": name,
            "metadata": {},
            "secrets": None,
            "schedules": None,
            "is_active": False,
            "sourceId": str(test_source.id),
        },
        context_value=context,
    )

    assert result.errors is None
    assert result.data["createConnection"]["id"] != None
    assert result.data["createConnection"]["name"] == name


@pytest.mark.django_db
async def test_update_connection(test_context):
    context, organisation, workspace, user, membership = test_context
    connection = await generate_connection(workspace)

    mutation = """
        mutation UpdateConnection($id: ID!, $namespace: String!, $name: String!, $metadata: JSON!, $secrets: JSON, $schedules: JSON, $is_active: Boolean) {
            updateConnection(id: $id, namespace: $namespace, name: $name, metadata: $metadata, secrets: $secrets, schedules: $schedules, is_active: $is_active) {
                id
                name
            }
        }
    """

    name = generate_connection_name()

    result = await schema.execute(
        mutation,
        variable_values={
            "id": str(connection.id),
            "namespace": "default",
            "name": name,
            "metadata": {},
            "secrets": {
                "a": "hello",
            },
            "schedules": None,
            "is_active": False,
        },
        context_value=context,
    )

    assert result.errors is None
    assert result.data["updateConnection"] == {
        "id": str(connection.id),
        "name": name,
    }


@pytest.mark.django_db
async def test_update_connection_source_name(test_context):
    context, organisation, workspace, user, membership = test_context
    connection = await generate_connection(workspace)

    mutation = """
        mutation UpdateConnection($id: ID!, $namespace: String!, $name: String!, $metadata: JSON!, $secrets: JSON, $schedules: JSON, $is_active: Boolean, $sourceName: String) {
            updateConnection(id: $id, namespace: $namespace, name: $name, metadata: $metadata, secrets: $secrets, schedules: $schedules, is_active: $is_active, sourceName: $sourceName) {
                id
                name
                source {
                    id
                    name
                }
            }
        }
    """

    name = generate_connection_name()

    result = await schema.execute(
        mutation,
        variable_values={
            "id": str(connection.id),
            "namespace": "default",
            "name": name,
            "metadata": {},
            "secrets": {
                "a": "hello",
            },
            "schedules": None,
            "is_active": False,
            "sourceName": "test2",
        },
        context_value=context,
    )

    assert result.errors is None
    assert result.data["updateConnection"]["id"] == str(connection.id)
    assert result.data["updateConnection"]["name"] == name
    assert result.data["updateConnection"]["source"]["name"] == "test2"


@pytest.mark.django_db
async def test_update_connection_source_id(test_context):
    context, organisation, workspace, user, membership = test_context
    connection = await generate_connection(workspace)

    source = await generate_source(workspace)

    mutation = """
        mutation UpdateConnection($id: ID!, $namespace: String!, $name: String!, $metadata: JSON!, $secrets: JSON, $schedules: JSON, $is_active: Boolean, $sourceId: ID!) {
            updateConnection(id: $id, namespace: $namespace, name: $name, metadata: $metadata, secrets: $secrets, schedules: $schedules, is_active: $is_active, sourceId: $sourceId) {
                id
                name
                source {
                    id
                    name
                }
            }
        }
    """

    name = generate_connection_name()

    result = await schema.execute(
        mutation,
        variable_values={
            "id": str(connection.id),
            "namespace": "default",
            "name": name,
            "metadata": {},
            "secrets": {
                "a": "hello",
            },
            "schedules": None,
            "is_active": False,
            "sourceId": str(source.id),
        },
        context_value=context,
    )

    assert result.errors is None
    assert result.data["updateConnection"]["id"] == str(connection.id)
    assert result.data["updateConnection"]["name"] == name
    assert result.data["updateConnection"]["source"]["id"] == str(source.id)


@pytest.mark.django_db
async def test_update_connection_with_schedule(test_context):
    context, organisation, workspace, user, membership = test_context
    connection = await generate_connection(workspace)

    mutation = """
        mutation UpdateConnection($id: ID!, $namespace: String!, $name: String!, $metadata: JSON!, $secrets: JSON, $schedules: JSON, $is_active: Boolean) {
            updateConnection(id: $id, namespace: $namespace, name: $name, metadata: $metadata, secrets: $secrets, schedules: $schedules, is_active: $is_active) {
                id
                name
            }
        }
    """

    name = generate_connection_name()

    result = await schema.execute(
        mutation,
        variable_values={
            "id": str(connection.id),
            "namespace": "default",
            "name": name,
            "metadata": {},
            "secrets": None,
            "schedules": {
                "type": "cron",
                "cron": {
                    "minutes": "*",
                    "hours": "*",
                    "day_of_week": "*",
                    "day_of_month": "*",
                    "month_of_year": "*",
                },
            },
            "is_active": False,
        },
        context_value=context,
    )

    assert result.errors is None
    assert result.data["updateConnection"] == {
        "id": str(connection.id),
        "name": name,
    }


@pytest.mark.django_db
async def test_update_connection_with_incorrect_schedule(test_context):
    context, organisation, workspace, user, membership = test_context
    connection = await generate_connection(workspace)

    mutation = """
        mutation UpdateConnection($id: ID!, $namespace: String!, $name: String!, $metadata: JSON!, $secrets: JSON, $schedules: JSON, $is_active: Boolean) {
            updateConnection(id: $id, namespace: $namespace, name: $name, metadata: $metadata, secrets: $secrets, schedules: $schedules, is_active: $is_active) {
                id
                name
            }
        }
    """

    result = await schema.execute(
        mutation,
        variable_values={
            "id": str(connection.id),
            "namespace": "default",
            "name": generate_connection_name(),
            "metadata": {},
            "secrets": None,
            "schedules": {"type": "blah"},
            "is_active": False,
        },
        context_value=context,
    )

    assert (
        str(result.errors) == "[GraphQLError('Schedule type not found', locations=[SourceLocation(line=3, column=13)],"
        " path=['updateConnection'])]"
    )
    assert result.data is None


@pytest.mark.django_db
async def test_update_connection_no_membership(test_context):
    context, organisation, workspace, user, membership = test_context
    workspace2 = await generate_workspace(organisation)
    connection = await generate_connection(workspace2)

    mutation = """
        mutation UpdateConnection($id: ID!, $namespace: String!, $name: String!, $metadata: JSON!, $secrets: JSON, $schedules: JSON, $is_active: Boolean) {
            updateConnection(id: $id, namespace: $namespace, name: $name, metadata: $metadata, secrets: $secrets, schedules: $schedules, is_active: $is_active) {
                id
                name
            }
        }
    """

    result = await schema.execute(
        mutation,
        variable_values={
            "id": str(connection.id),
            "namespace": "default",
            "name": generate_connection_name(),
            "metadata": {},
            "secrets": None,
            "schedules": None,
            "is_active": False,
        },
        context_value=context,
    )

    assert (
        str(result.errors)
        == """[GraphQLError("Can't find connection", locations=[SourceLocation(line=3, column=13)], path=['updateConnection'])]"""
    )
    assert result.data is None


@pytest.mark.django_db
async def test_update_connection_temp(test_context):
    context, organisation, workspace, user, membership = test_context
    connection = await generate_connection(workspace, temp=False)

    mutation = """
        mutation UpdateConnection($id: ID!, $temp: Boolean) {
            updateConnection(id: $id, temp: $temp) {
                id
                temp
            }
        }
    """

    result = await schema.execute(
        mutation,
        variable_values={
            "id": str(connection.id),
            "temp": True,
        },
        context_value=context,
    )

    assert result.errors is None
    assert result.data["updateConnection"] == {
        "id": str(connection.id),
        "temp": True,
    }

    await connection.arefresh_from_db()

    assert connection.temp is True


@pytest.mark.django_db
async def test_update_connection_validated(test_context):
    context, organisation, workspace, user, membership = test_context
    connection = await generate_connection(workspace, validated=False)

    mutation = """
        mutation UpdateConnection($id: ID!, $validated: Boolean) {
            updateConnection(id: $id, validated: $validated) {
                id
                validated
            }
        }
    """

    result = await schema.execute(
        mutation,
        variable_values={
            "id": str(connection.id),
            "validated": True,
        },
        context_value=context,
    )

    assert result.errors is None
    assert result.data["updateConnection"] == {
        "id": str(connection.id),
        "validated": True,
    }

    await connection.arefresh_from_db()

    assert connection.validated is True


@pytest.mark.django_db
async def test_run_connection(test_context):
    context, organisation, workspace, user, membership = test_context
    connection = await generate_connection(workspace)

    mutation = """
        mutation RunConnection($connectionId: ID!) {
            runConnection(connectionId: $connectionId) {
                id
                connection {
                    id
                }
            }
        }
    """

    result = await schema.execute(
        mutation,
        variable_values={
            "connectionId": str(connection.id),
        },
        context_value=context,
    )

    assert result.errors is None
    assert result.data["runConnection"]["connection"] == {
        "id": str(connection.id),
    }


@pytest.mark.django_db(transaction=True)
async def test_rerun_connection_reuses_selected_run_file(test_context, mocker, settings, tmp_path):
    set_current_tenant(None)
    context, _, workspace, _, _ = test_context
    settings.MEDIA_ROOT = tmp_path
    connector = await generate_connector()
    connector.slug = ConnectorSlugs.FLAT_FILE
    await connector.asave(update_fields=["slug"])
    connection = await generate_connection(workspace, connector=connector)
    run_fields = {"connection": connection, "workspace": workspace, "source_id": connection.source_id}
    original = await Run.objects.acreate(**run_fields)
    latest = await Run.objects.acreate(**run_fields)
    csv = Path(__file__).with_name("airline-safety.csv")
    original_file = await RunFile.objects.acreate(run=original, file=SimpleUploadedFile(csv.name, csv.read_bytes()))
    await RunFile.objects.acreate(run=latest, file=f"run_{latest.id}/unavailable.csv")
    mocker.patch("connections.mutations.process_run.delay", side_effect=process_run)

    result = await schema.execute(
        """
        mutation RunConnection($connectionId: ID!, $runId: ID!) {
            runConnection(connectionId: $connectionId, runId: $runId) {
                id
            }
        }
        """,
        variable_values={"connectionId": str(connection.id), "runId": str(original.id)},
        context_value=context,
    )

    assert result.errors is None
    rerun = await Run.objects.aget(pk=result.data["runConnection"]["id"])
    assert rerun.status == "success"
    rerun_file = await rerun.files.aget()
    assert rerun_file.id != original_file.id
    assert rerun_file.file.name == original_file.file.name


@pytest.mark.django_db
async def test_run_connection_no_membership(test_context):
    context, organisation, workspace, user, membership = test_context
    workspace2 = await generate_workspace(organisation)
    connection = await generate_connection(workspace2)

    mutation = """
        mutation RunConnection($connectionId: ID!) {
            runConnection(connectionId: $connectionId) {
                id
            }
        }
    """

    result = await schema.execute(
        mutation,
        variable_values={
            "connectionId": str(connection.id),
        },
        context_value=context,
    )

    assert (
        str(result.errors)
        == """[GraphQLError("Can't find connection", locations=[SourceLocation(line=3, column=13)], path=['runConnection'])]"""
    )
    assert result.data is None


@pytest.mark.django_db
async def test_run_connection_postgres(test_context):
    context, organisation, workspace, user, membership = test_context
    connection = await generate_connection(workspace)

    mutation = """
        mutation RunConnection($connectionId: ID!) {
            runConnection(connectionId: $connectionId) {
                id
                connection {
                    id
                }
            }
        }
    """

    result = await schema.execute(
        mutation,
        variable_values={
            "connectionId": str(connection.id),
        },
        context_value=context,
    )

    assert result.errors is None
    assert result.data["runConnection"]["connection"] == {
        "id": str(connection.id),
    }


@pytest.mark.django_db
async def test_delete_connection(test_context):
    context, organisation, workspace, user, membership = test_context
    connection = await generate_connection(workspace)

    mutation = """
        mutation DeleteConnection($id: ID!) {
            deleteConnection(id: $id) {
                id
            }
        }
    """

    result = await schema.execute(
        mutation,
        variable_values={
            "id": str(connection.id),
        },
        context_value=context,
    )

    assert result.errors is None
    assert result.data["deleteConnection"]["id"] == str(connection.id)

    with pytest.raises(Exception) as e_info:
        await Connection.objects.aget(id=connection.id)

    assert str(e_info.value) == "Connection matching query does not exist."
