"""Confirmed style preferences. The Live tool can only propose a change."""
from typing import Literal, Self
from fastapi import HTTPException
from google.api_core.exceptions import AlreadyExists, FailedPrecondition, GoogleAPICallError
from google.cloud import firestore
from pydantic import BaseModel, ConfigDict, Field, model_validator

COLORS = ["black","white","off white","beige","stone","brown","chocolate","grey","charcoal",
          "silver","navy","blue","green","pastel yellow"]
OPTIONS = {
    "styles":["quiet luxury","minimalist","modest","smart casual","business","casual","evening"],
    "colors":COLORS, "disliked_colors":COLORS,
    "preferred_materials":["cotton","linen","wool","silk","leather","lyocell","satin","polyester","viscose"],
    "patterns":["solid","stripe","embroidered"],
    "occasions":["office","casual","evening","formal","summer","smart casual","modest","daytime","party"],
    "retailers":["Mango","Zara","Massimo Dutti","Next","Namshi"],
    "fits":["fitted","regular","loose","slim","oversized","relaxed"],
}
CATEGORIES = ["top","shirt","bottom","trousers","jeans","skirt","dress","outerwear","abaya","shoes"]
Coverage = Literal["prefer","require"]


class Profile(BaseModel):
    model_config = ConfigDict(extra="forbid",strict=True)
    revision: int = Field(default=0,ge=0)
    gender: Literal["women","men"] | None = None
    budget_aed: int | None = Field(default=None,ge=1,le=20000)
    modest: bool = False  # legacy combined requirement
    sleeves: Coverage | None = None
    length: Coverage | None = None
    colors: list[str] = []
    disliked_colors: list[str] = []
    styles: list[str] = []
    fits: list[str] = []
    preferred_materials: list[str] = []
    patterns: list[str] = []
    occasions: list[str] = []
    retailers: list[str] = []
    sizes: dict[str,str] = {}

    @model_validator(mode="after")
    def validate_preferences(self) -> Self:
        import re
        for field, choices in OPTIONS.items():
            allowed = {v.casefold():v for v in choices}
            values = [v.strip().casefold() for v in getattr(self,field)]
            if not set(values).issubset(allowed):
                raise ValueError("Unsupported preference")
            setattr(self,field,list(dict.fromkeys(allowed[v] for v in values)))
        if set(self.colors).intersection(self.disliked_colors):
            raise ValueError("Choose either favorite or disliked for each color")
        if any(k not in CATEGORIES or not re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9 ./+-]{0,15}",v)
               for k,v in self.sizes.items()):
            raise ValueError("Invalid size")
        self.sizes = {k:v.strip().upper() for k,v in self.sizes.items()}
        if self.modest:
            self.sleeves=self.length="require"
            self.modest=False
        return self

    def confirmed(self) -> dict:
        return self.model_dump(exclude_defaults=True,exclude={"revision"})


class ProfileStore:
    def __init__(self, db: firestore.Client):
        self.db=db

    def _ref(self, uid: str):
        if not uid or "/" in uid or uid in (".",".."):
            raise HTTPException(403,"Invalid account.")
        return self.db.collection("users").document(uid).collection("profiles").document("current")

    def get(self, uid: str, default: Profile) -> Profile:
        try:
            data=self._ref(uid).get(timeout=4,retry=None).to_dict()
            return Profile(revision=data["revision"],**data["preferences"]) if data else default
        except GoogleAPICallError:
            raise HTTPException(503,"Style Memory is unavailable. Reconnect and try again.") from None

    def __setitem__(self, uid: str, profile: Profile) -> None:
        ref=self._ref(uid)
        try:
            snap=ref.get(timeout=4,retry=None)
            if (snap.to_dict() or {}).get("revision",0)!=profile.revision:
                raise HTTPException(409,"Your preferences changed elsewhere. Reload before saving.")
            data=dict(preferences=profile.confirmed(),revision=profile.revision+1)
            if snap.exists:
                # Replace the entire preference map so forgotten values disappear.
                ref.update(data,
                           option=self.db.write_option(last_update_time=snap.update_time),retry=None,timeout=4)
            else:
                ref.create(data,retry=None,timeout=4)
            profile.revision=data["revision"]
        except (AlreadyExists,FailedPrecondition):
            raise HTTPException(409,"Your preferences changed elsewhere. Reload before saving.") from None
        except GoogleAPICallError:
            raise HTTPException(503,"Could not verify your save. Reload Style Memory before retrying.") from None


class MemoryChange(BaseModel):
    model_config=ConfigDict(extra="forbid",strict=True)
    action: Literal["remember","update","forget"]
    field: str
    value: str = Field(default="",max_length=40)
    previous: str = Field(default="",max_length=40)

    def propose(self, saved: Profile) -> Profile:
        data=saved.model_dump()
        key=self.field
        value=self.value.strip()
        forget=self.action=="forget"
        if key in OPTIONS:
            values=data[key]
            old=value if forget else self.previous
            if self.action=="update" and not old and len(values)>1:
                raise ValueError("Specify the previous value")
            if forget or self.action=="update":
                if old and old.casefold() not in [v.casefold() for v in values]:
                    raise ValueError("Unknown preference")
                values=[v for v in values if old and v.casefold()!=old.casefold()]
            data[key]=values if forget else [*values,value]
            if not forget and key in ("colors","disliked_colors"):
                other="colors" if key=="disliked_colors" else "disliked_colors"
                if value.casefold() in data[other]:
                    raise ValueError("Remove the opposite color preference first")
        elif key in CATEGORIES:
            if forget:
                data["sizes"].pop(key,None)
            else:
                data["sizes"][key]=value
        elif key in ("budget_aed","gender","sleeves","length"):
            data[key]=None if forget else int(value) if key=="budget_aed" else value
        else:
            raise ValueError("Unknown preference")
        return Profile.model_validate(data)
