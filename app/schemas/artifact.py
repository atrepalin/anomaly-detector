import json
from typing import Any

import fsspec
import joblib
from pydantic import BaseModel, Field


class BaseArtifact(BaseModel):
    url: str
    kwargs: dict[str, Any] = Field(default_factory=dict)
    serialization_kwargs: dict[str, Any] = Field(default_factory=dict)

    def save(self):
        raise NotImplementedError()

    def load(self):
        raise NotImplementedError()


class JsonArtifact(BaseArtifact):
    def save(self, value: dict[str, Any]):
        options = dict(self.serialization_kwargs)

        options.setdefault("ensure_ascii", False)
        options.setdefault("indent", 2)
        payload = json.dumps(value, **options)

        with fsspec.open(self.url, "wt", **self.kwargs) as stream:
            stream.write(payload)

    def load(self) -> dict[str, Any]:
        with fsspec.open(self.url, "rt", **self.kwargs) as stream:
            return json.load(stream)


class JoblibArtifact(BaseArtifact):
    def save(self, value: Any):
        with fsspec.open(self.url, "wb", **self.kwargs) as stream:
            joblib.dump(value, stream, **self.serialization_kwargs)

    def load(self):
        with fsspec.open(self.url, "rb", **self.kwargs) as stream:
            return joblib.load(stream)


class Artifacts(BaseModel):
    preprocessor: JsonArtifact
    model: JoblibArtifact
