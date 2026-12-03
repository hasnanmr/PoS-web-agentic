"""Owner catalog — wireframes O5 (Menu, Add-on & Harga Outlet), O6 (Resep & Bahan) and O6b
(Bahan setengah jadi, T-150).

T-016 to T-019, T-022. Contract: docs/architecture/screen-endpoint-map.md → O5, O6.
Menu photos (T-132) live in the private `menu-photos` bucket; responses carry a short-lived
signed `photo_url`. WhatsApp catalog sync (T-051) comes later.
"""

from __future__ import annotations

import asyncio
import logging
from decimal import Decimal
from typing import Annotated, Literal
from uuid import UUID

from fastapi import APIRouter, Query, Request, Response, status
from pydantic import BaseModel, Field, StringConstraints

from app import db
from app.api.errors import ApiError
from app.api.photos import attach_photo_urls, storage
from app.auth.deps import OwnerOnly
from app.core import catalog as core
from app.core import prep_items as prep_core
from app.core.errors import ValidationFailedError
from app.storage import StorageError

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/v1/owner", tags=["owner: catalog"])

Quantity = Decimal
# Names are trimmed before validation: the DB requires 1-120 chars after trim.
Name120 = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=120)]
Name60 = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=60)]
Unit = Literal["g", "ml", "pcs"]
DisplayUnit = Literal["g", "kg", "ml", "L", "pcs"]
CATALOG_SYNC = "not_configured"  # WhatsApp catalog sync (T-051) is not part of the POS demo


class ProductRow(BaseModel):
    id: UUID
    name: str
    category: str | None
    is_owner_pick: bool
    is_sample: bool
    has_photo: bool
    photo_url: str | None = Field(default=None, description="Signed, short-lived")
    addon_group_count: int
    ingredient_count: int
    price: int | None
    status: Literal["active", "sold_out", "inactive"]


class OutletPriceItem(BaseModel):
    outlet_id: UUID
    price: int | None = Field(default=None, ge=0, le=100_000_000)


class OutletPriceRow(BaseModel):
    outlet_id: UUID
    outlet_name: str
    price: int | None


class RecipeLine(BaseModel):
    stock_item_id: UUID
    quantity: Quantity = Field(max_digits=14, decimal_places=3)


class RecipeLineRow(RecipeLine):
    stock_item: str
    unit: Unit
    kind: Literal["raw", "prep"] = "raw"  # O6 picker labels prep items "· setengah jadi"


class OptionPrice(BaseModel):
    outlet_id: UUID
    price: int


class AddonOptionRow(BaseModel):
    id: UUID
    name: str
    sort_order: int
    prices: list[OptionPrice]
    recipe: list[RecipeLineRow]


class AddonGroupRow(BaseModel):
    id: UUID
    name: str
    selection: Literal["single", "multiple"]
    is_required: bool
    max_select: int | None = None
    sort_order: int
    options: list[AddonOptionRow]


class ProductDetail(BaseModel):
    id: UUID
    name: str
    category: str | None
    description: str | None
    is_owner_pick: bool
    is_active: bool
    is_sample: bool
    has_photo: bool
    photo_url: str | None = Field(default=None, description="Signed, short-lived")
    tags: list[str]
    prices: list[OutletPriceRow]
    addon_groups: list[AddonGroupRow]
    catalog_sync: str = CATALOG_SYNC


class ProductCreate(BaseModel):
    name: Name120
    category: str | None = Field(default=None, max_length=60)
    description: str | None = Field(default=None, max_length=500)
    is_owner_pick: bool = False
    # A new item has no photo yet, so it starts Nonaktif (true → 422 photo_required).
    is_active: bool = False
    tags: list[str] = Field(default_factory=list, max_length=20)


class ProductPatch(BaseModel):
    name: Name120 | None = None
    category: str | None = Field(default=None, max_length=60)
    description: str | None = Field(default=None, max_length=500)
    is_owner_pick: bool | None = None
    is_active: bool | None = None
    tags: list[str] | None = Field(default=None, max_length=20)


class AddonOptionInput(BaseModel):
    id: UUID | None = None
    name: Name60
    prices: list[OutletPriceItem] = Field(default_factory=list)


class AddonGroupInput(BaseModel):
    name: Name60
    selection: Literal["single", "multiple"] = "single"
    is_required: bool = False
    # "maks N" for a multiple-choice group (null = no cap); 2..9 and below the option count.
    max_select: int | None = Field(default=None, ge=2, le=9)
    options: list[AddonOptionInput] = Field(min_length=1, max_length=10)


class StockItemRow(BaseModel):
    id: UUID
    name: str
    unit: Unit
    display_unit: DisplayUnit | None
    kind: Literal["raw", "prep"]
    batch_yield: Decimal | None
    thresholds: list[dict[str, UUID | Decimal]]


class StockItemCreate(BaseModel):
    name: Name120
    unit: Unit
    display_unit: DisplayUnit | None = None
    kind: Literal["raw", "prep"] = "raw"


class StockItemPatch(BaseModel):
    name: Name120 | None = None
    unit: Unit | None = None
    display_unit: DisplayUnit | None = None
    kind: Literal["raw", "prep"] | None = None


# Prep items (O6b, T-150) ---------------------------------------------------------------------


class PrepItemRow(BaseModel):
    stock_item_id: UUID
    name: str
    unit: Unit
    display_unit: DisplayUnit | None
    batch_yield: Decimal | None
    ingredient_count: int


class PrepRecipeLineIn(BaseModel):
    stock_item_id: UUID
    quantity: Quantity = Field(gt=0, max_digits=14, decimal_places=3)


class PrepRecipeIn(BaseModel):
    batch_yield: Quantity = Field(gt=0, max_digits=14, decimal_places=3)
    lines: list[PrepRecipeLineIn]


class PrepRecipeLine(BaseModel):
    stock_item_id: UUID
    name: str
    unit: Unit
    display_unit: DisplayUnit | None
    quantity: Decimal


class PrepUsedIn(BaseModel):
    product_id: UUID | None
    addon_option_id: UUID | None
    name: str
    quantity: Decimal


class PrepRecipe(BaseModel):
    stock_item_id: UUID
    name: str
    unit: Unit
    display_unit: DisplayUnit | None
    batch_yield: Decimal | None
    lines: list[PrepRecipeLine]
    used_in: list[PrepUsedIn]


class ProductionCapacity(BaseModel):
    outlet_id: UUID
    outlet: str
    batches_possible: int
    limiting_stock_item: str | None


class ThresholdItem(BaseModel):
    outlet_id: UUID
    low_threshold: Quantity = Field(ge=0, max_digits=14, decimal_places=3)


class Availability(BaseModel):
    outlet_id: UUID
    outlet_name: str
    portions_available: int
    sold_out: bool
    limiting_stock_item: str | None


class Created(BaseModel):
    id: UUID
    catalog_sync: str = CATALOG_SYNC


def _pool(request: Request):  # type: ignore[no-untyped-def]
    return request.app.state.db_pool


async def _detail(request: Request, row: dict) -> ProductDetail:  # type: ignore[type-arg]
    await attach_photo_urls(request, [row])
    return ProductDetail(**row)


def _prices(items: list[OutletPriceItem]) -> list[core.OutletPrice]:
    return [core.OutletPrice(p.outlet_id, p.price) for p in items]


# Products (O5) -----------------------------------------------------------------------------


@router.get("/products")
async def list_products(
    request: Request,
    owner: OwnerOnly,
    price_outlet_id: UUID | None = None,
    q: str | None = Query(default=None, max_length=60),
    category: str | None = None,
    status_filter: Literal["all", "active", "sold_out", "inactive"] = Query("all", alias="status"),
) -> list[ProductRow]:
    async with db.transaction(_pool(request), owner.actor()) as conn:
        rows = await core.list_products(
            conn, price_outlet_id=price_outlet_id, q=q, category=category, status=status_filter
        )
    await attach_photo_urls(request, rows)
    return [ProductRow(**r) for r in rows]


@router.post("/products", status_code=status.HTTP_201_CREATED)
async def create_product(body: ProductCreate, request: Request, owner: OwnerOnly) -> ProductDetail:
    ctx = owner.actor()
    fields = body.model_dump(exclude={"tags"})
    async with db.transaction(_pool(request), ctx) as conn:
        product_id = await core.create_product(conn, ctx, fields, body.tags)
        row = await core.get_product(conn, product_id)
    return await _detail(request, row)


@router.get("/products/{product_id}")
async def get_product(product_id: UUID, request: Request, owner: OwnerOnly) -> ProductDetail:
    async with db.transaction(_pool(request), owner.actor()) as conn:
        row = await core.get_product(conn, product_id)
    return await _detail(request, row)


@router.patch("/products/{product_id}")
async def update_product(
    product_id: UUID, body: ProductPatch, request: Request, owner: OwnerOnly
) -> ProductDetail:
    ctx = owner.actor()
    sent = body.model_dump(exclude_unset=True)
    tags = sent.pop("tags", None)
    fields = {k: v for k, v in sent.items() if v is not None or k in ("category", "description")}
    async with db.transaction(_pool(request), ctx) as conn:
        await core.update_product(conn, ctx, product_id, fields, tags)
        row = await core.get_product(conn, product_id)
    return await _detail(request, row)


@router.put(
    "/products/{product_id}/photo",
    openapi_extra={
        "requestBody": {
            "required": True,
            "content": {
                t: {"schema": {"type": "string", "format": "binary"}}
                for t in ("image/jpeg", "image/png", "image/webp")
            },
        }
    },
)
async def put_photo(product_id: UUID, request: Request, owner: OwnerOnly) -> ProductDetail:
    """O5 "Foto * ⇪": the raw JPG/PNG/WebP as the request body (max 5 MB). Replaces the
    current photo; the old object is removed after the change is saved."""
    store = storage(request)
    if store is None:
        raise ApiError(503, "storage_not_configured", "SUPABASE_URL / SERVICE_ROLE_KEY not set")
    data = await _read_capped(request, core.PHOTO_MAX_BYTES)
    kind = core.validate_photo(request.headers.get("content-type", ""), data)
    bucket = request.app.state.settings.menu_photo_bucket
    ctx = owner.actor()
    async with db.transaction(_pool(request), ctx) as conn:
        await core.get_product(conn, product_id)  # 404 before uploading anything
    path = core.photo_object_path(ctx.tenant_id, product_id, kind)  # type: ignore[arg-type]
    try:
        await asyncio.to_thread(store.upload, bucket, path, data, kind)
    except StorageError as exc:
        logger.warning("menu photo upload failed: %s", exc)
        raise ApiError(502, "storage_failed", "the photo could not be stored") from None
    try:
        async with db.transaction(_pool(request), ctx) as conn:
            old = await core.set_photo(conn, ctx, product_id, path)
            row = await core.get_product(conn, product_id)
    except Exception:
        await _remove_quietly(store, bucket, [path])  # nothing points at it
        raise
    if old:
        await _remove_quietly(store, bucket, [old])
    return await _detail(request, row)


async def _read_capped(request: Request, limit: int) -> bytes:
    """The request body, refused as soon as it passes `limit` bytes, also when the client
    sends no Content-Length (chunked), so a large upload is never held in memory."""
    too_big = ValidationFailedError("the photo is larger than 5 MB", {"field": "photo"})
    declared = request.headers.get("content-length", "")
    if declared.isdigit() and int(declared) > limit:
        raise too_big
    chunks: list[bytes] = []
    size = 0
    async for chunk in request.stream():
        size += len(chunk)
        if size > limit:
            raise too_big
        chunks.append(chunk)
    return b"".join(chunks)


async def _remove_quietly(store, bucket: str, paths: list[str]) -> None:  # type: ignore[no-untyped-def]
    try:
        await asyncio.to_thread(store.remove, bucket, paths)
    except StorageError as exc:  # an orphan object is harmless; log and move on
        logger.warning("menu photo removal failed: %s", exc)


@router.delete("/products/{product_id}")
async def delete_product(product_id: UUID, request: Request, owner: OwnerOnly) -> dict[str, str]:
    ctx = owner.actor()
    async with db.transaction(_pool(request), ctx) as conn:
        outcome, photo = await core.delete_product(conn, ctx, product_id)
    store = storage(request)
    if photo and store is not None:  # nothing points at the object any more
        await _remove_quietly(store, request.app.state.settings.menu_photo_bucket, [photo])
    return {"result": outcome}


@router.put("/products/{product_id}/prices")
async def set_prices(
    product_id: UUID, body: list[OutletPriceItem], request: Request, owner: OwnerOnly
) -> list[OutletPriceRow]:
    ctx = owner.actor()
    async with db.transaction(_pool(request), ctx) as conn:
        await core.set_product_prices(conn, ctx, product_id, _prices(body))
        row = await core.get_product(conn, product_id)
    return [OutletPriceRow(**p) for p in row["prices"]]


# Add-on groups (O5) ------------------------------------------------------------------------


async def _save_group(
    request: Request,
    owner: OwnerOnly,
    body: AddonGroupInput,
    *,
    product_id: UUID | None,
    group_id: UUID | None,
) -> ProductDetail:
    ctx = owner.actor()
    options = [core.OptionInput(o.id, o.name, _prices(o.prices)) for o in body.options]
    async with db.transaction(_pool(request), ctx) as conn:
        gid = await core.save_addon_group(
            conn,
            ctx,
            product_id=product_id,
            group_id=group_id,
            name=body.name,
            selection=body.selection,
            is_required=body.is_required,
            options=options,
            max_select=body.max_select,
        )
        cur = await conn.execute("select product_id from app.addon_groups where id = %s", (gid,))
        pid = (await cur.fetchone())[0]  # type: ignore[index]
        row = await core.get_product(conn, pid)
    return await _detail(request, row)


@router.post("/products/{product_id}/addon-groups", status_code=status.HTTP_201_CREATED)
async def create_addon_group(
    product_id: UUID, body: AddonGroupInput, request: Request, owner: OwnerOnly
) -> ProductDetail:
    return await _save_group(request, owner, body, product_id=product_id, group_id=None)


@router.patch("/addon-groups/{group_id}")
async def update_addon_group(
    group_id: UUID, body: AddonGroupInput, request: Request, owner: OwnerOnly
) -> ProductDetail:
    return await _save_group(request, owner, body, product_id=None, group_id=group_id)


@router.delete("/addon-groups/{group_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_addon_group(group_id: UUID, request: Request, owner: OwnerOnly) -> Response:
    ctx = owner.actor()
    async with db.transaction(_pool(request), ctx) as conn:
        await core.delete_addon_group(conn, ctx, group_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.put("/products/{product_id}/addon-groups/order", status_code=status.HTTP_204_NO_CONTENT)
async def reorder_addon_groups(
    product_id: UUID, body: list[UUID], request: Request, owner: OwnerOnly
) -> Response:
    ctx = owner.actor()
    async with db.transaction(_pool(request), ctx) as conn:
        await core.reorder_addon_groups(conn, ctx, product_id, body)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


# Recipes (O6) ------------------------------------------------------------------------------


@router.get("/products/{product_id}/recipe")
async def get_product_recipe(
    product_id: UUID, request: Request, owner: OwnerOnly
) -> list[RecipeLineRow]:
    async with db.transaction(_pool(request), owner.actor()) as conn:
        await core.get_product(conn, product_id)
        rows = await core.get_recipe(conn, product_id=product_id)
    return [RecipeLineRow(**r) for r in rows]


@router.put("/products/{product_id}/recipe")
async def set_product_recipe(
    product_id: UUID, body: list[RecipeLine], request: Request, owner: OwnerOnly
) -> list[RecipeLineRow]:
    ctx = owner.actor()
    lines = [(line.stock_item_id, line.quantity) for line in body]
    async with db.transaction(_pool(request), ctx) as conn:
        await core.set_recipe(conn, ctx, lines, product_id=product_id)
        rows = await core.get_recipe(conn, product_id=product_id)
    return [RecipeLineRow(**r) for r in rows]


@router.get("/addon-options/{option_id}/recipe")
async def get_option_recipe(
    option_id: UUID, request: Request, owner: OwnerOnly
) -> list[RecipeLineRow]:
    async with db.transaction(_pool(request), owner.actor()) as conn:
        rows = await core.get_recipe(conn, option_id=option_id)
    return [RecipeLineRow(**r) for r in rows]


@router.put("/addon-options/{option_id}/recipe")
async def set_option_recipe(
    option_id: UUID, body: list[RecipeLine], request: Request, owner: OwnerOnly
) -> list[RecipeLineRow]:
    ctx = owner.actor()
    lines = [(line.stock_item_id, line.quantity) for line in body]
    async with db.transaction(_pool(request), ctx) as conn:
        await core.set_recipe(conn, ctx, lines, option_id=option_id)
        rows = await core.get_recipe(conn, option_id=option_id)
    return [RecipeLineRow(**r) for r in rows]


@router.get("/products/{product_id}/availability")
async def product_availability(
    product_id: UUID, request: Request, owner: OwnerOnly
) -> list[Availability]:
    async with db.transaction(_pool(request), owner.actor()) as conn:
        rows = await core.product_availability(conn, product_id)
    return [Availability(**r) for r in rows]


# Stock items (O6 "Daftar bahan", "Threshold per outlet") ----------------------------------


@router.get("/stock-items")
async def list_stock_items(request: Request, owner: OwnerOnly) -> list[StockItemRow]:
    async with db.transaction(_pool(request), owner.actor()) as conn:
        rows = await core.list_stock_items(conn)
    return [StockItemRow(**r) for r in rows]


@router.post("/stock-items", status_code=status.HTTP_201_CREATED)
async def create_stock_item(body: StockItemCreate, request: Request, owner: OwnerOnly) -> Created:
    ctx = owner.actor()
    async with db.transaction(_pool(request), ctx) as conn:
        item_id = await core.create_stock_item(conn, ctx, **body.model_dump())
    return Created(id=item_id)


@router.patch("/stock-items/{item_id}", status_code=status.HTTP_204_NO_CONTENT)
async def update_stock_item(
    item_id: UUID, body: StockItemPatch, request: Request, owner: OwnerOnly
) -> Response:
    ctx = owner.actor()
    fields = body.model_dump(exclude_unset=True)
    for required in ("name", "unit", "kind"):
        if fields.get(required) is None:
            fields.pop(required, None)
    async with db.transaction(_pool(request), ctx) as conn:
        await core.update_stock_item(conn, ctx, item_id, fields)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.delete("/stock-items/{item_id}", status_code=status.HTTP_204_NO_CONTENT)
async def archive_stock_item(item_id: UUID, request: Request, owner: OwnerOnly) -> Response:
    ctx = owner.actor()
    async with db.transaction(_pool(request), ctx) as conn:
        await core.archive_stock_item(conn, ctx, item_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.put("/stock-items/{item_id}/thresholds", status_code=status.HTTP_204_NO_CONTENT)
async def set_thresholds(
    item_id: UUID, body: list[ThresholdItem], request: Request, owner: OwnerOnly
) -> Response:
    ctx = owner.actor()
    async with db.transaction(_pool(request), ctx) as conn:
        await core.set_thresholds(conn, ctx, item_id, {t.outlet_id: t.low_threshold for t in body})
    return Response(status_code=status.HTTP_204_NO_CONTENT)


# Prep items (O6b "Bahan setengah jadi", T-150) ---------------------------------------------


@router.get("/prep-items")
async def list_prep_items(request: Request, owner: OwnerOnly) -> list[PrepItemRow]:
    async with db.transaction(_pool(request), owner.actor()) as conn:
        rows = await prep_core.list_prep_items(conn)
    return [PrepItemRow(**r) for r in rows]


@router.get("/prep-items/{item_id}/recipe")
async def get_prep_recipe(item_id: UUID, request: Request, owner: OwnerOnly) -> PrepRecipe:
    async with db.transaction(_pool(request), owner.actor()) as conn:
        row = await prep_core.get_recipe(conn, item_id)
    return PrepRecipe(**row)


@router.put("/prep-items/{item_id}/recipe")
async def set_prep_recipe(
    item_id: UUID, body: PrepRecipeIn, request: Request, owner: OwnerOnly
) -> PrepRecipe:
    ctx = owner.actor()
    async with db.transaction(_pool(request), ctx) as conn:
        await prep_core.set_recipe(
            conn,
            ctx,
            item_id,
            batch_yield=body.batch_yield,
            lines=[(line.stock_item_id, line.quantity) for line in body.lines],
        )
        row = await prep_core.get_recipe(conn, item_id)
    return PrepRecipe(**row)


@router.get("/prep-items/{item_id}/production-capacity")
async def prep_production_capacity(
    item_id: UUID, request: Request, owner: OwnerOnly
) -> list[ProductionCapacity]:
    async with db.transaction(_pool(request), owner.actor()) as conn:
        rows = await prep_core.production_capacity(conn, item_id)
    return [ProductionCapacity(**r) for r in rows]
