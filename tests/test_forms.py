import json

import pytest

from emmett import App
from emmett.forms import ModelForm
from emmett.orm import Database, Field, Model
from emmett.tools import service


class FormItem(Model):
    name = Field(default="new item")
    quantity = Field.int(default=lambda: 3)


@pytest.fixture
def client(tmp_path):
    app = App(__name__, root_path=str(tmp_path))
    db = Database(app, auto_migrate=True)
    db.define_models(FormItem)
    with db.connection():
        existing = FormItem.new(name="before edit", quantity=4)
        assert existing.save()
        existing_id = existing.id
    app.pipeline = [db.pipe]

    @app.route("/<str:mode>", methods=["GET", "POST"])
    @service.json
    async def item_form(mode):
        form = await ModelForm(
            FormItem,
            record_id=existing_id if mode == "edit" else None,
            keepvalues=mode == "keep",
            csrf=False,
        )
        record = FormItem.get(form.params.id) if form.accepted else None
        return {
            "accepted": form.accepted,
            "name": form.input_params.name,
            "quantity": form.input_params.quantity,
            "saved_name": record.name if record else None,
            "saved_quantity": record.quantity if record else None,
        }

    return app.test_client()


@pytest.mark.parametrize(
    "mode, expected_name, expected_quantity",
    [
        ("new", "new item", 3),
        ("keep", "submitted value", "7"),
        ("edit", "submitted value", 7),
    ],
)
def test_model_form_values_after_success(client, mode, expected_name, expected_quantity):
    response = client.post(f"/{mode}", data={"_csrf_token": "undef", "name": "submitted value", "quantity": "7"})
    assert response.status == 200
    assert json.loads(response.data) == {
        "accepted": True,
        "name": expected_name,
        "quantity": expected_quantity,
        "saved_name": "submitted value",
        "saved_quantity": 7,
    }


def test_model_form_starts_with_record_values(client):
    response = client.get("/edit")
    assert response.status == 200
    assert json.loads(response.data) == {
        "accepted": False,
        "name": "before edit",
        "quantity": 4,
        "saved_name": None,
        "saved_quantity": None,
    }
