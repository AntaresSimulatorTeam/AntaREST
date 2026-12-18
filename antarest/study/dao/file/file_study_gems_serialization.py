# Copyright (c) 2026, RTE (https://www.rte-france.com)
#
# See AUTHORS.txt
#
# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at http://mozilla.org/MPL/2.0/.
#
# SPDX-License-Identifier: MPL-2.0
#
# This file is part of the Antares project.
"""
Conversion between the GEMS files, which use kebab-case keys, and the GEMS models, which use camelCase aliases.
"""

from functools import cache
from types import UnionType
from typing import Annotated, Any, Callable, TypeVar, Union, get_args, get_origin

from pydantic import BaseModel

from antarest.core.utils.string import to_kebab_case

ModelT = TypeVar("ModelT", bound=BaseModel)

_Converter = Callable[[Any], Any]


def parse_gems_file(model_class: type[ModelT], content: Any) -> ModelT:
    """
    Parses the content of a GEMS file: its kebab-case keys are renamed to the aliases of the model fields.
    """
    return model_class.model_validate(_model_converter(model_class, to_file=False)(content))


def dump_gems_file(model: BaseModel, *, exclude_unset: bool = False, exclude_none: bool = False) -> dict[str, Any]:
    """
    Dumps a GEMS model to the content of a GEMS file: the aliases of the model fields are renamed to kebab-case.
    """
    content = model.model_dump(mode="json", by_alias=True, exclude_unset=exclude_unset, exclude_none=exclude_none)
    result = _model_converter(type(model), to_file=True)(content)
    assert isinstance(result, dict)
    return result


@cache
def _model_converter(model_class: type[BaseModel], *, to_file: bool) -> _Converter:
    """Compile the field renames once per model and direction, preserving unknown keys."""
    fields: dict[str, tuple[str, _Converter | None]] = {}
    for name, field in model_class.model_fields.items():
        # For mc_scenario, the YAML key is mc-scenario and the model alias is mcScenario.
        file_key, model_key = to_kebab_case(name), field.alias or name
        # Writing maps {"mcScenario": 0} to {"mc-scenario": 0}. Reading swaps the keys.
        source_key, target_key = (model_key, file_key) if to_file else (file_key, model_key)
        fields[source_key] = (target_key, _compile(field.annotation, to_file=to_file))

    def convert(content: Any) -> Any:
        if not isinstance(content, dict):
            return content
        renamed = {}
        for key, value in content.items():
            # Unknown fields such as my-extra-key keep their original key and value.
            target_key, converter = fields.get(key, (key, None))
            renamed[target_key] = converter(value) if converter else value
        return renamed

    return convert


def _compile(annotation: Any, *, to_file: bool) -> _Converter | None:
    """Compile renames for nested models, leaving scalars and free-form values alone."""
    # For list[GemsComponent], origin is list and args is (GemsComponent,).
    # For _IntegerStrategy | None, args is (_IntegerStrategy, type(None)).
    # For a plain class like str, origin is None and args is ().
    origin = get_origin(annotation)
    args = get_args(annotation)
    if origin is Annotated:
        return _compile(args[0], to_file=to_file)
    if origin in (Union, UnionType):
        # For _IntegerStrategy | None, only _IntegerStrategy needs a converter.
        for arg in args:
            if converter := _compile(arg, to_file=to_file):
                return converter
    if origin is list:
        # A list of components renames fields inside each component.
        item_converter = _compile(args[0], to_file=to_file)
        if item_converter is None:
            return None
        return lambda content: [item_converter(item) for item in content] if isinstance(content, list) else content
    if origin is dict:
        # A scenario group ID like my_group stays as-is while mcScenario becomes mc-scenario in YAML.
        value_converter = _compile(args[1], to_file=to_file)
        if value_converter is None:
            return None
        return lambda content: (
            {key: value_converter(value) for key, value in content.items()} if isinstance(content, dict) else content
        )
    if isinstance(annotation, type) and issubclass(annotation, BaseModel):
        # Resolve lazily to support recursive models.
        return lambda content: _model_converter(annotation, to_file=to_file)(content)
    # Basic types need no value converter. For example, mc-scenario keeps its integer value.
    return None
