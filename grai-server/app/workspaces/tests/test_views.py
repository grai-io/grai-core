import uuid

import pytest
from django.urls import reverse

from workspaces.models import Membership, Organisation, Workspace, WorkspaceAPIKey


@pytest.fixture
def create_organisation(name: str = None):
    return Organisation.objects.create(name=str(uuid.uuid4()) if name is None else name)


@pytest.fixture
def create_workspace(create_organisation, name: str = None):
    return Workspace.objects.create(
        name=str(uuid.uuid4()) if name is None else name,
        organisation=create_organisation,
    )


@pytest.fixture
def create_workspace2(create_organisation, name: str = None):
    return Workspace.objects.create(
        name=str(uuid.uuid4()) if name is None else name,
        organisation=create_organisation,
    )


@pytest.fixture
def test_password():
    return "strong-test-pass"


def generate_username():
    return f"{str(uuid.uuid4())}@gmail.com"


@pytest.fixture
def create_user(db, django_user_model, test_password):
    def make_user(**kwargs):
        kwargs["password"] = test_password
        kwargs.setdefault("username", generate_username())
        return django_user_model.objects.create_user(**kwargs)

    return make_user


@pytest.fixture
def auto_login_user(client, create_user, test_password, create_workspace):
    def make_auto_login(user=None, workspace=None):
        if user is None:
            user = create_user()
            client.login(username=user.username, password=test_password)
        if workspace is None:
            workspace = create_workspace
        Membership.objects.create(role="admin", user=user, workspace=workspace)
        return client, user, workspace

    return make_auto_login


@pytest.fixture
def api_key(create_user, create_workspace):
    user = create_user()
    api_key, key = WorkspaceAPIKey.objects.create_key(
        name="ContentAP-tests", workspace=create_workspace, created_by=user
    )
    return key


@pytest.fixture
def api_client():
    from rest_framework.test import APIClient

    return APIClient()


@pytest.mark.django_db
class TestWorkspacesUserAuth:
    def test_get_workspaces(self, auto_login_user):
        client, user, workspace = auto_login_user()
        url = reverse("workspaces:workspaces-list")
        response = client.get(url)
        assert response.status_code == 200, f"verb `get` failed on workspaces with status {response.status_code}"
        workspaces = list(response.json()["results"])
        assert len(workspaces) == 1

    def test_get_workspace_has_ref(self, auto_login_user):
        client, user, workspace = auto_login_user()
        url = reverse("workspaces:workspaces-list")
        response = client.get(url)
        workspace = response.json()["results"][0]
        assert "ref" in workspace, "workspace should have ref"

    def test_get_workspaces_by_name(self, auto_login_user, create_organisation, create_workspace2):
        client, user, workspace = auto_login_user()
        url = reverse(f"workspaces:workspaces-list")
        response = client.get(f"{url}?name={workspace.name}")
        assert response.status_code == 200, f"verb `get` failed on workspaces with status {response.status_code}"
        workspaces = list(response.json()["results"])
        assert len(workspaces) == 1

    def test_get_workspaces_by_ref(self, auto_login_user, create_organisation, create_workspace2):
        client, user, workspace = auto_login_user()
        url = reverse(f"workspaces:workspaces-list")
        response = client.get(f"{url}?ref={create_organisation.name}/{workspace.name}")
        assert response.status_code == 200, f"verb `get` failed on workspaces with status {response.status_code}"
        workspaces = list(response.json()["results"])
        assert len(workspaces) == 1

    def test_get_workspaces_by_ref_incorrect_format(self, auto_login_user, create_organisation, create_workspace2):
        client, user, workspace = auto_login_user()
        url = reverse(f"workspaces:workspaces-list")

        with pytest.raises(Exception) as e_info:
            response = client.get(f"{url}?ref={create_organisation.name}{workspace.name}")

        assert str(e_info.value) == "Incorrect format, should be organisation/workspace"

    def test_get_workspaces_no_membership(self, auto_login_user, create_organisation):
        client, user, workspace = auto_login_user()
        Workspace.objects.create(name="abc2", organisation=create_organisation)
        url = reverse("workspaces:workspaces-list")
        response = client.get(url)
        assert response.status_code == 200, f"verb `get` failed on workspaces with status {response.status_code}"
        workspaces = list(response.json()["results"])
        assert len(workspaces) == 1


@pytest.mark.django_db
class TestWorkspacesApiKeyAuth:
    def test_get_workspaces(self, api_client, api_key):
        api_client.credentials(HTTP_AUTHORIZATION=f"Api-Key {api_key}")
        url = reverse("workspaces:workspaces-list")
        response = api_client.get(url)
        assert response.status_code == 200, f"verb `get` failed on workspaces with status {response.status_code}"
        workspaces = list(response.json()["results"])
        assert len(workspaces) == 1

    def test_get_workspaces_wrong_key(self, api_client, api_key, create_organisation):
        api_client.credentials(HTTP_AUTHORIZATION=f"Api-Key {api_key}")
        Workspace.objects.create(name="abc2", organisation=create_organisation)
        url = reverse("workspaces:workspaces-list")
        response = api_client.get(url)
        assert response.status_code == 200, f"verb `get` failed on workspaces with status {response.status_code}"
        workspaces = list(response.json()["results"])
        assert len(workspaces) == 1


@pytest.mark.django_db
class TestWorkspaceUserAuth:
    def test_get_workspace(self, auto_login_user):
        client, user, workspace = auto_login_user()
        url = reverse("workspaces:workspaces-detail", kwargs={"pk": str(workspace.id)})
        response = client.get(url)
        assert response.status_code == 200, f"verb `get` failed on workspaces with status {response.status_code}"

    def test_get_workspace_no_membership(self, auto_login_user, create_organisation):
        client, user, workspace = auto_login_user()
        workspace2 = Workspace.objects.create(name="abc2", organisation=create_organisation)
        url = reverse("workspaces:workspaces-detail", kwargs={"pk": str(workspace2.id)})
        response = client.get(url)
        assert response.status_code == 404, f"verb `get` failed on workspaces with status {response.status_code}"


@pytest.mark.django_db
class TestWorkspaceApiKeyAuth:
    def test_get_workspace(self, api_client, api_key, create_workspace):
        api_client.credentials(HTTP_AUTHORIZATION=f"Api-Key {api_key}")
        url = reverse("workspaces:workspaces-detail", kwargs={"pk": str(create_workspace.id)})
        response = api_client.get(url)
        assert response.status_code == 200, f"verb `get` failed on workspaces with status {response.status_code}"

    def test_get_workspace_wrong_key(self, api_client, api_key, create_organisation):
        api_client.credentials(HTTP_AUTHORIZATION=f"Api-Key {api_key}")
        workspace2 = Workspace.objects.create(name="abc2", organisation=create_organisation)
        url = reverse("workspaces:workspaces-detail", kwargs={"pk": str(workspace2.id)})
        response = api_client.get(url)
        assert response.status_code == 404, f"verb `get` failed on workspaces with status {response.status_code}"


#################### Memberships ####################


@pytest.mark.django_db
class TestMemberships:
    @pytest.mark.filterwarnings("error::django.core.paginator.UnorderedObjectListWarning")
    def test_get_memberships_pages_have_stable_order(self, auto_login_user, create_user):
        client, _, workspace = auto_login_user()
        Membership.objects.create(role="admin", user=create_user(), workspace=workspace)
        first = client.get(reverse("workspaces:memberships-list"), {"size": 1})
        second = client.get(first.json()["next"])
        ids = [page.json()["results"][0]["id"] for page in (first, second)]
        member_ids = Membership.objects.filter(workspace=workspace).values_list("pk", flat=True)
        assert ids == sorted(map(str, member_ids))

    def test_get_memberships(self, auto_login_user):
        client, user, workspace = auto_login_user()
        url = reverse("workspaces:memberships-list")
        response = client.get(url)
        assert response.status_code == 200, f"verb `get` failed on memberships with status {response.status_code}"
        memberships = list(response.json()["results"])
        assert len(memberships) == 1

    def test_get_memberships_filter_by_is_active(self, auto_login_user):
        client, user, workspace = auto_login_user()
        url = reverse("workspaces:memberships-list")
        response = client.get(f"{url}?is_active=1")
        assert response.status_code == 200, f"verb `get` failed on memberships with status {response.status_code}"
        memberships = list(response.json()["results"])
        assert len(memberships) == 1
