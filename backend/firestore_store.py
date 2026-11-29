from datetime import date, datetime, timezone
from typing import Any

from flask import g, has_app_context
from google.cloud import firestore
from google.cloud.firestore_v1.base_query import FieldFilter

from firebase_service import get_firestore_client


def _to_naive_utc_datetime(val: Any):
    if val is None or val == "":
        return None
    if isinstance(val, datetime):
        if val.tzinfo is not None:
            return val.astimezone(timezone.utc).replace(tzinfo=None)
        return val
    if isinstance(val, str):
        s = val.strip().replace("Z", "+00:00")
        dt = datetime.fromisoformat(s)
        if dt.tzinfo is not None:
            return dt.astimezone(timezone.utc).replace(tzinfo=None)
        return dt
    return None


def _to_date(val: Any):
    if val is None or val == "":
        return None
    if isinstance(val, datetime):
        return val.date()
    if isinstance(val, date):
        return val
    if isinstance(val, str):
        return date.fromisoformat(val.strip()[:10])
    return None


def _encode_value(val: Any):
    if isinstance(val, datetime):
        if val.tzinfo is not None:
            val = val.astimezone(timezone.utc).replace(tzinfo=None)
        return val.isoformat()
    if isinstance(val, date):
        return val.isoformat()
    return val


class FieldExpr:
    """Column expression proxy enabling Model.field == val, !=, >=, in_, asc, desc."""

    def __init__(self, model_cls, name: str):
        self.model_cls = model_cls
        self.name = name

    def __eq__(self, other):  # type: ignore[override]
        return Predicate(self.name, "==", other)

    def __ne__(self, other):  # type: ignore[override]
        return Predicate(self.name, "!=", other)

    def __ge__(self, other):
        return Predicate(self.name, ">=", other)

    def __le__(self, other):
        return Predicate(self.name, "<=", other)

    def __gt__(self, other):
        return Predicate(self.name, ">", other)

    def __lt__(self, other):
        return Predicate(self.name, "<", other)

    def in_(self, values):
        return Predicate(self.name, "in", list(values or []))

    def asc(self):
        return OrderBy(self.name, desc=False)

    def desc(self):
        return OrderBy(self.name, desc=True)


class Predicate:
    def __init__(self, field: str, op: str, value: Any):
        self.field = field
        self.op = op
        self.value = value


class OrderBy:
    def __init__(self, field: str, desc: bool = False):
        self.field = field
        self.desc = desc


class ModelMeta(type):
    def __getattr__(cls, item: str):
        if item == "query":
            return FirestoreQuery(cls)
        fields = cls.__dict__.get("_fields") or {}
        if item in fields or item == "id":
            return FieldExpr(cls, item)
        raise AttributeError(f"type object {cls.__name__!r} has no attribute {item!r}")


class FirestoreModel(metaclass=ModelMeta):
    """Lightweight Firestore-backed model supporting SQLAlchemy-like attribute access."""

    __collection__: str = ""
    _fields: dict[str, Any] = {}
    _date_fields: tuple[str, ...] = ()
    _datetime_fields: tuple[str, ...] = ()
    _auto_update_fields: tuple[str, ...] = ()

    def __init__(self, **kwargs):
        self.__dict__["_loaded"] = False
        self.__dict__["_dirty"] = True
        self.__dict__["id"] = kwargs.pop("id", None)
        for name, default in self._fields.items():
            if name in kwargs:
                val = kwargs[name]
            else:
                val = default() if callable(default) else default
            if name in self._date_fields:
                val = _to_date(val)
            elif name in self._datetime_fields:
                val = _to_naive_utc_datetime(val)
            self.__dict__[name] = val

    def __setattr__(self, name: str, value: Any):
        if name in self._date_fields:
            value = _to_date(value)
        elif name in self._datetime_fields:
            value = _to_naive_utc_datetime(value)
        self.__dict__[name] = value
        if not name.startswith("_"):
            self.__dict__["_dirty"] = True

    @classmethod
    def from_dict(cls, data: dict[str, Any]):
        obj = cls(**data)
        obj.__dict__["_loaded"] = True
        obj.__dict__["_dirty"] = False
        return obj

    def to_dict(self) -> dict[str, Any]:
        out = {"id": self.id}
        for name in self._fields:
            out[name] = _encode_value(getattr(self, name, None))
        return out


class MemoryFirestoreBackend:
    """In-memory Firestore-compatible store used exclusively during automated pytest runs."""

    def __init__(self):
        self._collections: dict[str, dict[str, dict[str, Any]]] = {}
        self._counters: dict[str, int] = {}

    def next_id(self, collection: str) -> int:
        nxt = self._counters.get(collection, 0) + 1
        self._counters[collection] = nxt
        return nxt

    def get_doc(self, collection: str, doc_id: Any):
        col = self._collections.get(collection, {})
        data = col.get(str(doc_id))
        return dict(data) if data is not None else None

    def put_doc(self, collection: str, doc_id: Any, data: dict[str, Any]):
        col = self._collections.setdefault(collection, {})
        col[str(doc_id)] = dict(data)

    def delete_doc(self, collection: str, doc_id: Any):
        col = self._collections.get(collection, {})
        col.pop(str(doc_id), None)

    def list_docs(self, collection: str, predicates: list[Predicate]) -> list[dict[str, Any]]:
        col = self._collections.get(collection, {})
        return [dict(d) for d in col.values()]

    def reset(self):
        self._collections.clear()
        self._counters.clear()


class LiveFirestoreBackend:
    """Cloud Firestore backend via firebase-admin."""

    def __init__(self, app=None):
        self._app = app
        self._client = None

    @property
    def client(self):
        if self._client is None:
            cfg = self._app.config if self._app is not None else None
            self._client = get_firestore_client(config=cfg)
        return self._client

    def next_id(self, collection: str) -> int:
        counter_ref = self.client.collection("_counters").document(collection)
        transaction = self.client.transaction()

        @firestore.transactional
        def _increment(tx):
            snap = counter_ref.get(transaction=tx)
            current = int((snap.to_dict() or {}).get("next_id", 0)) if snap.exists else 0
            nxt = current + 1
            tx.set(counter_ref, {"next_id": nxt}, merge=True)
            return nxt

        return _increment(transaction)

    def get_doc(self, collection: str, doc_id: Any):
        snap = self.client.collection(collection).document(str(doc_id)).get()
        if not snap.exists:
            return None
        data = snap.to_dict() or {}
        if data.get("id") is None:
            try:
                data["id"] = int(snap.id)
            except (TypeError, ValueError):
                data["id"] = snap.id
        return data

    def put_doc(self, collection: str, doc_id: Any, data: dict[str, Any]):
        self.client.collection(collection).document(str(doc_id)).set(data)

    def delete_doc(self, collection: str, doc_id: Any):
        self.client.collection(collection).document(str(doc_id)).delete()

    def list_docs(self, collection: str, predicates: list[Predicate]) -> list[dict[str, Any]]:
        ref = self.client.collection(collection)
        # Apply a single selective equality predicate in Firestore (never needs composite indexes).
        preferred_order = ("id", "user_id", "email", "jti", "session_id", "google_id", "firebase_uid")
        chosen = None
        for pref in preferred_order:
            for p in predicates:
                if p.op == "==" and p.field == pref and p.value is not None:
                    chosen = p
                    break
            if chosen:
                break
        if chosen is None:
            for p in predicates:
                if p.op == "==" and p.value is not None:
                    chosen = p
                    break

        query = ref
        if chosen is not None:
            query = ref.where(filter=FieldFilter(chosen.field, "==", _encode_value(chosen.value)))

        out = []
        for snap in query.stream():
            d = snap.to_dict() or {}
            if d.get("id") is None:
                try:
                    d["id"] = int(snap.id)
                except (TypeError, ValueError):
                    d["id"] = snap.id
            out.append(d)
        return out


def _matches_predicate(obj, pred: Predicate) -> bool:
    val = getattr(obj, pred.field, None)
    target = pred.value
    if pred.op == "==":
        return val == target
    if pred.op == "!=":
        return val != target
    if pred.op == "in":
        return val in target
    if val is None or target is None:
        return False
    if pred.op == ">=":
        return val >= target
    if pred.op == "<=":
        return val <= target
    if pred.op == ">":
        return val > target
    if pred.op == "<":
        return val < target
    return False


class FirestoreQuery:
    def __init__(self, model_cls, predicates=None, orders=None, limit_n=None):
        self.model_cls = model_cls
        self._predicates = list(predicates or [])
        self._orders = list(orders or [])
        self._limit = limit_n

    def filter_by(self, **kwargs):
        preds = [Predicate(k, "==", v) for k, v in kwargs.items()]
        return FirestoreQuery(self.model_cls, self._predicates + preds, self._orders, self._limit)

    def filter(self, *predicates):
        return FirestoreQuery(self.model_cls, self._predicates + list(predicates), self._orders, self._limit)

    def order_by(self, *orders):
        return FirestoreQuery(self.model_cls, self._predicates, self._orders + list(orders), self._limit)

    def limit(self, n: int):
        return FirestoreQuery(self.model_cls, self._predicates, self._orders, int(n))

    def _execute(self) -> list:
        session = db.session
        st = session._state()
        backend = db.backend
        raw_docs = backend.list_docs(self.model_cls.__collection__, self._predicates)
        results = []
        for d in raw_docs:
            obj = st._attach_or_reuse(self.model_cls, d)
            if all(_matches_predicate(obj, p) for p in self._predicates):
                results.append(obj)

        # Include pending (flushed/added) matching objects not yet committed if in same session
        seen_keys = {(type(o).__collection__, o.id) for o in results if o.id is not None}
        for o in st._pending:
            if isinstance(o, self.model_cls) and (o.__collection__, o.id) not in seen_keys:
                if all(_matches_predicate(o, p) for p in self._predicates):
                    results.append(o)

        # Multi-pass stable sort from least-significant to most-significant OrderBy
        for order in reversed(self._orders):
            non_null = [o for o in results if getattr(o, order.field, None) is not None]
            nulls = [o for o in results if getattr(o, order.field, None) is None]
            non_null.sort(key=lambda o: getattr(o, order.field), reverse=order.desc)
            results = non_null + nulls

        if self._limit is not None:
            results = results[: self._limit]
        return results

    def all(self):
        return self._execute()

    def first(self):
        orig_limit = self._limit
        self._limit = 1 if not self._orders else self._limit
        rows = self._execute()
        self._limit = orig_limit
        return rows[0] if rows else None

    def count(self) -> int:
        return len(self._execute())

    def delete(self, synchronize_session=False) -> int:
        rows = self._execute()
        for row in rows:
            db.session.delete(row)
        return len(rows)

    def update(self, values: dict[str, Any]) -> int:
        rows = self._execute()
        for row in rows:
            for k, v in values.items():
                setattr(row, k, v)
        return len(rows)


class FirestoreSessionState:
    def __init__(self):
        self._pending: list[FirestoreModel] = []
        self._deleted: list[FirestoreModel] = []
        self._identity: dict[tuple[str, int], FirestoreModel] = {}

    def _attach_or_reuse(self, model_cls, data: dict[str, Any]):
        doc_id = data.get("id")
        key = (model_cls.__collection__, doc_id)
        existing = self._identity.get(key)
        if existing is not None:
            return existing
        obj = model_cls.from_dict(data)
        if doc_id is not None:
            self._identity[key] = obj
        return obj


class FirestoreSessionProxy:
    def _state(self) -> FirestoreSessionState:
        if has_app_context():
            st = getattr(g, "_fs_session", None)
            if st is None:
                st = FirestoreSessionState()
                g._fs_session = st
            return st
        return db._fallback_state

    def add(self, obj: FirestoreModel):
        st = self._state()
        if obj not in st._pending:
            st._pending.append(obj)
        if obj.id is not None:
            st._identity[(obj.__collection__, obj.id)] = obj

    def add_all(self, objs):
        for o in objs:
            self.add(o)

    def delete(self, obj: FirestoreModel):
        st = self._state()
        if obj in st._pending:
            st._pending.remove(obj)
        if obj.id is not None:
            st._identity.pop((obj.__collection__, obj.id), None)
            if obj not in st._deleted:
                st._deleted.append(obj)

    def get(self, model_cls, doc_id: Any):
        if doc_id is None:
            return None
        s_id = str(doc_id).strip()
        if not s_id:
            return None
        lookup_id = int(s_id) if s_id.isdigit() else s_id
        st = self._state()
        key = (model_cls.__collection__, lookup_id)
        if key in st._identity:
            return st._identity[key]
        data = db.backend.get_doc(model_cls.__collection__, lookup_id)
        if not data:
            return None
        return st._attach_or_reuse(model_cls, data)

    def flush(self):
        st = self._state()
        for obj in st._pending:
            if obj.id is None:
                obj.__dict__["id"] = db.backend.next_id(obj.__collection__)
                st._identity[(obj.__collection__, obj.id)] = obj

    def commit(self):
        st = self._state()
        backend = db.backend
        self.flush()

        for obj in list(st._deleted):
            if obj.id is not None:
                backend.delete_doc(obj.__collection__, obj.id)
        st._deleted.clear()

        for obj in list(st._pending):
            if obj.id is None:
                obj.__dict__["id"] = backend.next_id(obj.__collection__)
            backend.put_doc(obj.__collection__, obj.id, obj.to_dict())
            obj.__dict__["_loaded"] = True
            obj.__dict__["_dirty"] = False
            st._identity[(obj.__collection__, obj.id)] = obj
        st._pending.clear()

        for obj in list(st._identity.values()):
            if getattr(obj, "_dirty", False):
                for field in getattr(obj, "_auto_update_fields", ()):
                    obj.__dict__[field] = datetime.utcnow()
                backend.put_doc(obj.__collection__, obj.id, obj.to_dict())
                obj.__dict__["_dirty"] = False

    def remove(self):
        if has_app_context() and hasattr(g, "_fs_session"):
            delattr(g, "_fs_session")
        db._fallback_state = FirestoreSessionState()


class FirestoreDB:
    """Drop-in replacement for Flask-SQLAlchemy's db extension backed by Firestore."""

    def __init__(self):
        self.session = FirestoreSessionProxy()
        self._app = None
        self._live_backend = None
        self._memory_backend = MemoryFirestoreBackend()
        self._fallback_state = FirestoreSessionState()

    def init_app(self, app):
        self._app = app
        if app.config.get("TESTING"):
            self._memory_backend.reset()
        else:
            self._live_backend = LiveFirestoreBackend(app)

    @property
    def backend(self):
        if self._app is not None and self._app.config.get("TESTING"):
            return self._memory_backend
        if self._live_backend is None:
            self._live_backend = LiveFirestoreBackend(self._app)
        return self._live_backend

    def create_all(self):
        # Firestore creates collections on first document write; verify connectivity in live mode.
        if self._app is not None and self._app.config.get("TESTING"):
            return
        _ = self.backend.client

    def drop_all(self):
        if self._app is not None and self._app.config.get("TESTING"):
            self._memory_backend.reset()


db = FirestoreDB()
