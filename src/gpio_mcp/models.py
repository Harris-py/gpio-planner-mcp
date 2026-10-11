from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

BoardId = Literal[
    "uno-r3",
    "nano-atmega328p-new-bootloader",
    "mega2560-r3",
    "esp32-s3-devkitc-1-v1.1-n8r8",
    "esp32-s3-devkitc-1-v1.1-n8",
    "esp32-devkitc-v4-wroom32e-n4",
]
Kind = Literal[
    "led",
    "button",
    "potentiometer",
    "ds18b20",
    "ssd1306-3v3-i2c",
    "bme280-3v3-i2c",
    "bmp280-3v3-i2c",
    "aht20-3v3-i2c",
    "sht31-3v3-i2c",
    "bh1750-3v3-i2c",
    "mpu6050-3v3-i2c",
    "lis3dh-3v3-i2c",
    "veml7700-3v3-i2c",
    "sht40-3v3-i2c",
]
PinName = Annotated[str, Field(min_length=1, max_length=12)]


class StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)


class Component(StrictModel):
    # Prefix generated firmware symbols; IDs are never interpolated as raw code or paths.
    id: str = Field(pattern=r"^[a-z][a-z0-9_]{0,23}$")
    kind: Kind
    pins: dict[str, PinName] = Field(default_factory=dict, max_length=4)
    supply_v: Literal[3.3, 5.0] | None = None
    pwm: bool = False
    resistor_ohms: int = Field(default=680, ge=1, le=100000)
    address: int | None = Field(default=None, ge=1, le=126)

    @model_validator(mode="after")
    def relevant_options(self):
        from .catalog import component_profile

        profile = component_profile(self.kind)
        self.address = self.address if self.address is not None else profile.get("default_address", 60)
        if self.kind != "led" and (self.pwm or self.resistor_ohms != 680):
            raise ValueError("pwm and resistor_ohms are LED-only options")
        if "SDA" in profile["roles"]:
            if self.address not in profile["addresses"]:
                raise ValueError(f"address must be one of {profile['addresses']} for {self.kind}")
        elif self.address != 60:
            raise ValueError("address is only valid for I2C profiles")
        if self.kind in {"led", "button"} and self.supply_v is not None:
            raise ValueError("LED and button use the GPIO domain, not a separate supply")
        return self


class DesignRequest(StrictModel):
    board: BoardId
    components: list[Component] = Field(min_length=1, max_length=20)
    reserved_pins: list[PinName] = Field(default_factory=list, max_length=90)
    preserve_usb: bool = True
    preserve_jtag: bool = True

    @model_validator(mode="after")
    def unique_ids(self):
        ids = [c.id for c in self.components]
        if len(ids) != len(set(ids)):
            raise ValueError("component IDs must be unique")
        return self


class DesignError(ValueError):
    def __init__(self, code: str, message: str, details: dict | None = None):
        super().__init__(message)
        self.code = code
        self.details = details or {}

    def as_dict(self):
        return {"ok": False, "error": self.code, "message": str(self), "details": self.details}
