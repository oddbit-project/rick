from types import MappingProxyType

import pytest

from rick.filter import Filter
from rick.form import RequestRecord, field, record, recordset


class Child(RequestRecord):
    fields = {
        "name": field(validators="required"),
        "size": field(validators="numeric", filter="int"),
    }


class Middle(RequestRecord):
    fields = {"child": record(Child)}


class Parent(RequestRecord):
    fields = {
        "title": field(),
        "one": record(Child),
        "many": recordset(Child),
        "middle": record(Middle),
    }


class RequiredParent(RequestRecord):
    fields = {
        "one": record(Child, required=True),
        "many": recordset(Child, required=True),
    }


class Target:
    one = None
    many = None


NOT_DICT = {"dict": "value is not dictionary"}
NOT_LIST = {"list": "value is not a list"}


def raw_child():
    return {"name": "a", "size": "5", "is_admin": True}


def validated(data, cls=Parent):
    req = cls()
    assert req.is_valid(data), req.get_errors()
    return req


def is_valid_no_raise(req, data):
    try:
        return req.is_valid(data)
    except (AttributeError, TypeError) as e:
        pytest.fail("is_valid() raised {!r}".format(e))


# --- issue 22: the parent holds the sanitized nested values


def test_issue22_claim1_record_is_filtered():
    assert validated({"one": raw_child()}).get_data()["one"]["size"] == 5


def test_issue22_claim2_recordset_items_are_filtered():
    many = validated({"many": [raw_child(), raw_child()]}).get_data()["many"]
    assert [item["size"] for item in many] == [5, 5]


@pytest.mark.parametrize(
    "data, pick",
    [
        ({"one": raw_child()}, lambda d: d["one"]),
        ({"many": [raw_child()]}, lambda d: d["many"][0]),
        ({"middle": {"child": raw_child()}}, lambda d: d["middle"]["child"]),
    ],
)
def test_issue22_claim3_undeclared_keys_are_dropped(data, pick):
    assert pick(validated(data).get_data()) == {"name": "a", "size": 5}


def test_issue22_claim4_bind_and_bindx_are_sanitized():
    clean = {"name": "a", "size": 5}
    req = validated({"one": raw_child(), "many": [raw_child()]})

    obj = req.bind(Target)
    assert (obj.one, obj.many) == (clean, [clean])
    _, unmapped = req.bindx(object())
    assert unmapped == {"one": clean, "many": [clean]}


def test_issue22_guard_absent_nested_is_reset_to_none():
    req = validated({"one": raw_child(), "many": [raw_child()]})
    assert req.is_valid({"title": "x"})
    assert req.get_data() == {"title": "x", "one": None, "many": None, "middle": None}


def test_issue22_guard_empty_recordset_is_kept():
    assert validated({"many": []}).get_data()["many"] == []


def test_issue22_guard_custom_validator_runs_for_nested():
    class Hooked(Parent):
        def validator_one(self, data, t):
            self.add_error("one", "rejected")
            return False

    req = Hooked()
    assert not req.is_valid({"one": raw_child()})
    assert req.get_errors() == {"one": {"*": "rejected"}}


def test_issue22_guard_parent_filter_gets_sanitized_value():
    class Keys(Filter):
        def transform(self, src):
            return sorted(src)

    req = Parent()
    req.fields["one"].filter = Keys()
    assert req.is_valid({"one": raw_child()})
    assert req.get("one") == ["name", "size"]


# --- issue 28: malformed nested input is a validation error


@pytest.mark.parametrize("value", ["x", 5, []])
def test_issue28_claim1_record_not_a_mapping(value):
    req = Parent()
    assert is_valid_no_raise(req, {"one": value}) is False
    assert req.get_errors() == {"one": NOT_DICT}


@pytest.mark.parametrize("value", ["ab", 5, {"a": 1}])
def test_issue28_claim2_recordset_not_a_list(value):
    req = Parent()
    assert is_valid_no_raise(req, {"many": value}) is False
    assert req.get_errors() == {"many": NOT_LIST}


@pytest.mark.parametrize("item", ["x", None, 5])
def test_issue28_claim3_recordset_item_not_a_mapping(item):
    req = Parent()
    data = {"many": [raw_child(), item, {"size": "1"}]}
    assert is_valid_no_raise(req, data) is False
    assert req.get_errors() == {
        "many": {"_": {1: {"_": NOT_DICT}, 2: {"name": {"required": "value required"}}}}
    }


@pytest.mark.parametrize("name", ["one", "many"])
def test_issue28_claim4_optional_none_is_absent(name):
    req = Parent()
    assert is_valid_no_raise(req, {name: None}) is True
    assert req.get(name) is None


@pytest.mark.parametrize("name", ["one", "many"])
def test_issue28_claim5_required_none_is_an_error(name):
    req = RequiredParent()
    data = {"one": raw_child(), "many": [raw_child()], name: None}
    assert is_valid_no_raise(req, data) is False
    assert req.get_errors() == {name: {"required": "value required"}}


def test_issue28_guard_tuple_recordset_is_accepted():
    assert validated({"many": (raw_child(),)}).get("many")[0]["name"] == "a"


def test_issue28_guard_non_dict_mapping_is_accepted():
    req = validated({"one": MappingProxyType(raw_child())})
    assert req.get("one") == {"name": "a", "size": 5}


@pytest.mark.parametrize(
    "second", [{"kind": "owned", "owner": None}, {"kind": "owned"}]
)
def test_issue28_claim6_recordset_item_does_not_see_previous_item(second):
    class Item(RequestRecord):
        fields = {"kind": field(), "owner": record(Child)}

        def validator_kind(self, data, t):
            if self.get("owner") is None:
                self.add_error("kind", "owner required")
                return False
            return True

    class Items(RequestRecord):
        fields = {"items": recordset(Item)}

    req = Items()
    first = {"kind": "owned", "owner": raw_child()}
    assert is_valid_no_raise(req, {"items": [first, second]}) is False
    assert req.get_errors() == {"items": {"_": {1: {"kind": {"*": "owner required"}}}}}


def test_issue28_claim7_failed_call_does_not_keep_previous_value():
    req = validated({"one": raw_child()})
    assert is_valid_no_raise(req, {"one": "x"}) is False
    assert req.get("one") is None
