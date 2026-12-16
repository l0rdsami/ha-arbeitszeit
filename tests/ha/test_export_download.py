from datetime import timedelta
from pathlib import Path

import pytest
from yarl import URL

from ._export import admin_token, http_up, month
from ._helpers import setup
from ._store_data import KEY, file_of

NAME = "arbeitszeit_2026-12-03_2026-12-11.csv"
BASE = "/api/arbeitszeit/export"


async def ask(hass, hass_ws_client, **fields) -> dict:
    ws = await hass_ws_client(hass, await admin_token(hass))
    await ws.send_json_auto_id({"type": "arbeitszeit/export", **fields})
    return await ws.receive_json()


async def prepared(hass, hass_storage, freezer, hass_ws_client) -> dict:
    await http_up(hass)
    await month(hass, hass_storage, freezer)
    msg = await ask(hass, hass_ws_client, period="this_month")
    assert msg["success"], msg
    return msg["result"]


async def test_the_panel_gets_a_signed_path_and_the_file_downloads_without_login(
    hass, hass_storage, freezer, hass_ws_client, hass_client_no_auth, media
):
    result = await prepared(hass, hass_storage, freezer, hass_ws_client)

    assert result["name"] == NAME
    assert result["url"].startswith(f"{BASE}/{NAME}?authSig=")
    client = await hass_client_no_auth()
    response = await client.get(result["url"])
    assert response.status == 200
    assert response.content_type == "text/csv"
    assert NAME in response.headers["Content-Disposition"]
    assert "attachment" in response.headers["Content-Disposition"]
    assert response.headers["Cache-Control"] == "no-store"
    assert await response.read() == (media / "arbeitszeit" / NAME).read_bytes()


async def test_the_download_refuses_a_request_without_login_or_signature(
    hass, hass_storage, freezer, hass_ws_client, hass_client_no_auth, media
):
    await prepared(hass, hass_storage, freezer, hass_ws_client)
    client = await hass_client_no_auth()

    response = await client.get(f"{BASE}/{NAME}")

    assert response.status == 401


async def test_a_logged_in_request_can_download_without_a_signature(
    hass, hass_storage, freezer, hass_ws_client, hass_client, media
):
    await prepared(hass, hass_storage, freezer, hass_ws_client)
    client = await hass_client(await admin_token(hass))

    response = await client.get(f"{BASE}/{NAME}")

    assert response.status == 200


async def test_a_signed_path_stops_working_after_a_short_time(
    hass, hass_storage, freezer, hass_ws_client, hass_client_no_auth, media
):
    result = await prepared(hass, hass_storage, freezer, hass_ws_client)
    client = await hass_client_no_auth()
    freezer.tick(timedelta(minutes=10))

    response = await client.get(result["url"])

    assert response.status == 401


@pytest.mark.parametrize(
    "path",
    [
        "..%2Fsecret.csv",
        "%2e%2e%2fsecret.csv",
        "..%2F..%2Fsecret.csv",
        "notes.txt",
        "arbeitszeit_2026-12-03_2026-12-11.csv.bak",
        "arbeitszeit_2026-12-03_2026-12-11.CSV",
        "%2Fetc%2Fpasswd",
        "arbeitszeit_missing.csv",
        "arbeitszeit_2026-01-01_2026-01-31.csv",
    ],
)
async def test_only_export_files_of_the_folder_are_served(
    hass, hass_storage, freezer, hass_ws_client, hass_client, media, path
):
    await prepared(hass, hass_storage, freezer, hass_ws_client)
    (media / "secret.csv").write_text("secret")
    (media / "arbeitszeit" / "notes.txt").write_text("secret")
    (media / "arbeitszeit" / f"{NAME}.bak").write_text("secret")
    client = await hass_client(await admin_token(hass))

    response = await client.get(URL(f"{BASE}/{path}", encoded=True))

    assert response.status in (400, 404)
    assert "secret" not in await response.text()


async def test_a_deleted_file_is_not_found(
    hass, hass_storage, freezer, hass_ws_client, hass_client, media
):
    await prepared(hass, hass_storage, freezer, hass_ws_client)
    (media / "arbeitszeit" / NAME).unlink()
    client = await hass_client(await admin_token(hass))

    response = await client.get(f"{BASE}/{NAME}")

    assert response.status == 404


async def test_the_panel_command_reports_a_range_without_days_as_an_error(
    hass, hass_storage, freezer, hass_ws_client, media
):
    await http_up(hass)
    await month(hass, hass_storage, freezer)

    msg = await ask(hass, hass_ws_client, period="last_month")

    assert msg["success"] is False
    assert msg["error"]["code"] == "export_failed"
    assert list(media.iterdir()) == []


async def test_the_panel_command_takes_a_custom_range(
    hass, hass_storage, freezer, hass_ws_client, media
):
    await http_up(hass)
    await month(hass, hass_storage, freezer)

    msg = await ask(
        hass,
        hass_ws_client,
        period="custom",
        **{"from": "2026-12-07", "to": "2026-12-08"},
    )

    assert msg["result"]["name"] == "arbeitszeit_2026-12-07_2026-12-08.csv"
    assert (media / "arbeitszeit" / msg["result"]["name"]).is_file()


async def test_the_view_works_when_the_integration_was_set_up_after_http(
    hass, hass_storage, freezer, hass_client, media
):
    await http_up(hass)
    hass_storage[KEY] = file_of({})
    await setup(hass, freezer)
    folder: Path = media / "arbeitszeit"
    folder.mkdir()
    (folder / NAME).write_bytes(b"x")
    client = await hass_client(await admin_token(hass))

    assert (await client.get(f"{BASE}/{NAME}")).status == 200
