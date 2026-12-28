"""Server-only development shop. Every write is single dispatch."""
import logging
import os
import re
from decimal import Decimal
from threading import Lock
from time import monotonic
from typing import Any, Callable

import httpx
from dotenv import dotenv_values
from fastapi import HTTPException

from .lab import ROOT

VERSION = "2026-10"
TAG = "talla-championship-sandbox"


def require(ok: Any, message: str, code: int = 409) -> None:
    if not ok:
        raise HTTPException(code, message)


def fils(amount: str) -> int:
    value = Decimal(str(amount))*100
    require(value.is_finite() and value >= 0 and value == value.to_integral_value(), "Invalid AED amount.")
    return int(value)


def money(bag: dict) -> int:
    amount = bag["shopMoney"]
    require(amount["currencyCode"] == "AED", "Shop currency changed.")
    return fils(amount["amount"])


TOTALS = """currencyCode presentmentCurrencyCode taxesIncluded
subtotalPriceSet{shopMoney{amount currencyCode}}
totalShippingPriceSet{shopMoney{amount currencyCode}}
totalTaxSet{shopMoney{amount currencyCode}}
totalDiscountsSet{shopMoney{amount currencyCode}}
totalPriceSet{shopMoney{amount currencyCode}}"""
ITEM = "variant{id} quantity originalUnitPriceSet{shopMoney{amount currencyCode}}"
DRAFT = "id tags status "+TOTALS+" lineItems(first:50){nodes{"+ITEM+"}}"
ORDER = """id name createdAt tags displayFinancialStatus fullyPaid
totalPriceSet{shopMoney{amount currencyCode}}
lineItems(first:50){nodes{"""+ITEM+"}}"


def validate_lines(nodes: list, lines: list) -> None:
    actual = sorted((n["variant"]["id"], n["quantity"], money(n["originalUnitPriceSet"])) for n in nodes)
    expected = sorted((n["gid"], n["quantity"], n["price"]) for n in lines)
    require(actual == expected, "Shopify changed the selected variants, quantities or prices.")


def charges(data: dict, lines: list) -> dict:
    require(data["currencyCode"] == data["presentmentCurrencyCode"] == "AED", "Only AED is supported.")
    items = data["lineItems"]
    validate_lines(items if isinstance(items, list) else items["nodes"], lines)
    sub = money(data["subtotalPriceSet"])
    tax = money(data["totalTaxSet"])
    shipping = money(data["totalShippingPriceSet"])
    total = money(data["totalPriceSet"])
    included = data["taxesIncluded"]
    require(not money(data["totalDiscountsSet"]) and sub == sum(i["subtotal"] for i in lines)
            and total == sub+shipping+(0 if included else tax), "Unexpected charges or discounts. Review the store.")
    return dict(subtotal=sub, tax=tax, included=included, shipping=shipping, total=total)


class Rejected(HTTPException):
    """Explicit GraphQL validation failure before a draft exists."""


class Shopify:
    def __init__(self) -> None:
        settings = {**dotenv_values(ROOT/".env", interpolate=False), **os.environ}
        self.domain = settings.get("SHOPIFY_STORE_DOMAIN") or ""
        self.domain=self.domain.removeprefix("https://").rstrip("/")
        self.location = settings.get("SHOPIFY_LOCATION_ID") or ""
        if self.location.isdigit():
            self.location="gid://shopify/Location/"+self.location
        self.client = settings.get("SHOPIFY_CLIENT_ID")
        self.secret = settings.get("SHOPIFY_CLIENT_SECRET")
        self.enabled = (settings.get("SHOPIFY_ENABLED") == "true"
                        and settings.get("SHOPIFY_MODE") == "sandbox"
                        and settings.get("SHOPIFY_ALLOW_REAL_PAYMENTS") == "false"
                        and settings.get("SHOPIFY_APPROVED_DEV_STORE") == "true"
                        and settings.get("SHOPIFY_API_VERSION") == VERSION)
        self.lock = Lock()
        self.token = ""
        self.expires = 0.0

    def configured(self) -> None:
        require(self.enabled and self.client and self.secret and
                re.fullmatch(r"[a-z0-9][a-z0-9-]{0,61}[a-z0-9]\.myshopify\.com", self.domain)
                and re.fullmatch(r"gid://shopify/Location/[1-9][0-9]*", self.location),
                "Shopify development store is not configured. Your bag is saved.", 503)

    def _post(self, path: str, **options) -> dict:
        self.configured()
        try:
            with httpx.Client(timeout=15, follow_redirects=False, trust_env=False) as http:
                response = http.post("https://"+self.domain+"/admin/"+path, **options)
            if response.status_code == 400 and path=="oauth/access_token" and "app_not_installed" in response.text:
                raise HTTPException(503,"Install the configured Shopify app on the approved development store.")
            if response.status_code == 429:
                raise HTTPException(429,"Shopify rate limit reached. Wait before checking again.")
            if response.status_code in (401,403):
                self.expires = 0
                raise HTTPException(503,"Shopify rejected the app credentials or permissions.")
            require(response.is_success, f"Shopify returned HTTP {response.status_code}.",502)
            if path.endswith("graphql.json"):
                require(response.headers.get("X-Shopify-API-Version")==VERSION,"Unexpected Shopify API version.",503)
            data = response.json()
            require(isinstance(data,dict),"Invalid Shopify response.",502)
            return data
        except (httpx.HTTPError,ValueError):
            raise HTTPException(502,"Shopify timed out or returned an unreadable response.") from None

    def access(self) -> str:
        with self.lock:
            if self.expires <= monotonic():
                data = self._post("oauth/access_token",data=dict(grant_type="client_credentials",
                                  client_id=self.client,client_secret=self.secret))
                require(data.get("access_token") and isinstance(data.get("expires_in"),int),
                        "Shopify authentication failed.",503)
                self.token = data["access_token"]
                self.expires = monotonic()+data["expires_in"]-120
            return self.token

    def graphql(self, query: str, **variables) -> dict:
        data = self._post(f"api/{VERSION}/graphql.json",json=dict(query=query,variables=variables),
                          headers={"X-Shopify-Access-Token":self.access()})
        for error in data.get("errors") or []:
            code = (error.get("extensions") or {}).get("code")
            operation=next((op for op in ("draftOrderCalculate","draftOrderCreate","draftOrderComplete",
                "draftOrders","draftOrder","productVariants","currentAppInstallation") if op in query), "Admin API")
            logging.getLogger(__name__).warning("Shopify operation=%s code=%s version=%s", operation,
                code if isinstance(code,str) and re.fullmatch("[A-Z_]{1,48}",code) else "GRAPHQL_ERROR", VERSION)
            if code == "ACCESS_DENIED":
                if "protected-customer-data" in error.get("message",""):
                    raise HTTPException(403, f"Shopify denied {operation}. Enable Customer data under "
                        "Dev Dashboard > Settings > Access requests > Protected customer data.")
                raise HTTPException(403,f"Shopify denied {operation}. Check the installed app permissions.")
            if code == "THROTTLED":
                raise HTTPException(429,"Shopify is rate limiting requests.")
            raise HTTPException(502,"Shopify rejected the query. Check app permissions and API version.")
        require(data.get("data"),"Empty response from Shopify.",502)
        for payload in data["data"].values():
            if isinstance(payload,dict) and payload.get("userErrors"):
                err = payload["userErrors"][0]
                field = ".".join(err.get("field") or ["request"])
                error_type=Rejected if "draftOrderCreate" in data["data"] and not payload.get("draftOrder") else HTTPException
                raise error_type(409,"Shopify rejected "+re.sub(r"[^A-Za-z0-9_.]","",field)[:80]+".")
        return data["data"]

    def permissions(self) -> None:
        scopes=self.graphql("{currentAppInstallation{accessScopes{handle}}}")["currentAppInstallation"]["accessScopes"]
        granted={v["handle"] for v in scopes}
        granted.update(k.replace("write_","read_") for k in list(granted))
        missing={"read_products","read_inventory","read_locations","write_draft_orders","read_orders"}-granted
        require(not missing,"Missing scopes "+", ".join(sorted(missing)),403)

    def verify(self) -> str:
        data = self.graphql("""query($id:ID!){shop{id myshopifyDomain currencyCode plan{partnerDevelopment}}
                              location(id:$id){isActive fulfillmentService{handle}}}""",id=self.location)
        shop = data["shop"]
        require(shop["myshopifyDomain"]==self.domain and shop["plan"]["partnerDevelopment"] is True
                and shop["currencyCode"]=="AED" and data["location"] and data["location"]["isActive"],
                "The approved AED development store and active location could not be verified.",403)
        require((data["location"].get("fulfillmentService") or {}).get("handle") in (None,"manual"),
                "Manual inventory location required.")
        return shop["id"]

    @staticmethod
    def validate_variant(node: dict, line: dict) -> int:
        product=node["product"]
        require(node["sku"]==line["key"] and product["handle"]==line["product"].lower()
                and {"sandbox-only","sandbox-inventory"}.issubset(product["tags"])
                and product["status"]=="ACTIVE" and node["inventoryPolicy"]=="DENY"
                and {o["name"]:o["value"] for o in node["selectedOptions"]}==
                    {"Size":line["size"],"Color":line["color"]}, "Variant mismatch for "+line["key"])
        item=node["inventoryItem"]
        level=item["inventoryLevel"]
        qty=level["quantities"][0]["quantity"] if level and level["quantities"] else 0
        require(item["tracked"] and qty>=line.get("quantity",1),"Insufficient test stock for "+line["key"])
        return qty

    def check(self, lines: list, *, reprice: bool = False) -> None:
        nodes = self.graphql("""query($ids:[ID!]!,$loc:ID!){nodes(ids:$ids){... on ProductVariant{
          id sku price inventoryPolicy selectedOptions{name value} product{id handle status tags}
          inventoryItem{tracked requiresShipping inventoryLevel(locationId:$loc){quantities(names:["available"]){quantity}}}
        }}}""",ids=[i["gid"] for i in lines],loc=self.location)["nodes"]
        require(len(nodes)==len(lines),"Incomplete Shopify inventory.")
        for node,line in zip(nodes,lines):
            msg = line["name"]+" is unavailable or has changed. Refresh the sandbox catalog."
            require(node and node["id"]==line["gid"] and node["product"]["id"]==line["productGid"],msg)
            self.validate_variant(node,line)
            live=fils(node["price"])
            require(live>0,"A zero-price line cannot be used in this sandbox.")
            if reprice:
                line.update(price=live,subtotal=live*line["quantity"])
            else:
                require(live==line["price"],"Shopify price changed. Review your order again.")

    @staticmethod
    def inputs(lines: list) -> dict:
        return dict(lineItems=[dict(variantId=i["gid"],quantity=i["quantity"]) for i in lines],
                    presentmentCurrencyCode="AED",acceptAutomaticDiscounts=False)

    def calculate(self, lines: list) -> dict:
        self.permissions()
        result = self.graphql("mutation($input:DraftOrderInput!){draftOrderCalculate(input:$input){"
            "userErrors{field} calculatedDraftOrder{"+TOTALS+" lineItems{"+ITEM+"}}}}",
            input=self.inputs(lines))
        return charges(result["draftOrderCalculate"]["calculatedDraftOrder"],lines)

    def create(self, quote: dict, check: Callable[[],None]) -> dict:
        require(self.verify()==quote["store"],"Development store changed.")
        check()
        result = self.graphql("mutation($input:DraftOrderInput!){draftOrderCreate(input:$input){"
            "userErrors{field} draftOrder{"+DRAFT+"}}}",
            input=dict(**self.inputs(quote["lines"]),tags=[TAG,quote["id"]],visibleToCustomer=False))
        return result["draftOrderCreate"]["draftOrder"]

    def complete(self, draft: str, store: str, check: Callable[[],None]) -> dict:
        require(self.verify()==store,"Development store changed.")
        check()
        # Explicitly pending. Never omit this argument or supply a payment gateway.
        result = self.graphql("mutation($id:ID!){draftOrderComplete(id:$id,paymentPending:true){"
            "userErrors{field} draftOrder{id status order{"+ORDER+"}}}}",id=draft)
        return result["draftOrderComplete"]["draftOrder"]

    def reconcile(self, quote: dict, draft: str | None) -> dict:
        require(self.verify()==quote["store"],"Development store changed.")
        fields = "id tags status order{"+ORDER+"}"
        if draft:
            result = self.graphql("query($id:ID!){draftOrder(id:$id){"+fields+"}}",id=draft)["draftOrder"]
        else:
            nodes = self.graphql("query($q:String!){draftOrders(first:2,query:$q){nodes{"+fields+"}}}",
                                 q="tag:"+quote["id"])["draftOrders"]["nodes"]
            result = nodes[0] if len(nodes)==1 else None
        require(result and quote["id"] in result["tags"] and TAG in result["tags"],
                "No unique matching draft yet. Check Shopify Admin before any further action.")
        return result
