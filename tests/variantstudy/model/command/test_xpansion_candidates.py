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
import re

import pytest
from pydantic import ValidationError

from antarest.core.exceptions import BadCandidateFormatError, WrongLinkFormatError
from antarest.study.business.model.link_model import LinkCreation
from antarest.study.business.model.xpansion_model import (
    XpansionCandidate,
    XpansionCandidateCreation,
    XpansionLink,
    validate_xpansion_candidate,
)
from antarest.study.dao.file.file_study_dao import FileStudyTreeDao
from antarest.study.model import STUDY_VERSION_8_7
from antarest.study.storage.rawstudy.model.filesystem.factory import FileStudy
from antarest.study.storage.variantstudy.model.command.create_area import CreateArea
from antarest.study.storage.variantstudy.model.command.create_link import CreateLink
from antarest.study.storage.variantstudy.model.command.create_xpansion_candidate import CreateXpansionCandidate
from antarest.study.storage.variantstudy.model.command.icommand import ICommand
from antarest.study.storage.variantstudy.model.command.remove_xpansion_candidate import RemoveXpansionCandidate
from antarest.study.storage.variantstudy.model.command.replace_xpansion_candidate import ReplaceXpansionCandidate
from antarest.study.storage.variantstudy.model.command_context import CommandContext
from tests.helpers import build_dao_from_file_study


class TestXpansionCandidate:
    @staticmethod
    def set_up(empty_study: FileStudy, command_context: CommandContext) -> FileStudyTreeDao:
        dao = build_dao_from_file_study(empty_study, command_context)
        # Creates a link for candidates
        cmd: ICommand = CreateArea(command_context=command_context, area_name="at", study_version=STUDY_VERSION_8_7)
        cmd.apply(study_dao=dao)
        cmd = CreateArea(command_context=command_context, area_name="be", study_version=STUDY_VERSION_8_7)
        cmd.apply(study_dao=dao)
        cmd = CreateLink(
            parameters=LinkCreation(),
            area1="at",
            area2="be",
            command_context=command_context,
            study_version=STUDY_VERSION_8_7,
        )
        cmd.apply(study_dao=dao)

        # Creates a default xpansion configuration
        empty_study.tree.save(
            {"user": {"expansion": {"capa": {}, "weights": {}, "constraints": {}, "settings": {}, "candidates": {}}}}
        )

        # Creates capacity files for candidates
        xpansion_path = empty_study.config.study_path / "user" / "expansion"
        (xpansion_path / "capa" / "capa1.txt").touch()
        (xpansion_path / "capa" / "capa2.txt").touch()
        (xpansion_path / "capa" / "capa3.txt").touch()
        (xpansion_path / "capa" / "capa4.txt").touch()
        return dao

    def test_nominal_case(self, empty_study_870: FileStudy, command_context: CommandContext) -> None:
        empty_study = empty_study_870
        dao = self.set_up(empty_study, command_context)

        # Creates 2 candidates
        cmd: ICommand = CreateXpansionCandidate(
            candidate=XpansionCandidateCreation(
                name="cdt_1", link=XpansionLink(area_from="at", area_to="be"), annual_cost_per_mw=12, max_investment=100
            ),
            command_context=command_context,
            study_version=STUDY_VERSION_8_7,
        )
        output = cmd.apply(study_dao=dao)
        assert output.status, output.message

        cmd = CreateXpansionCandidate(
            candidate=XpansionCandidateCreation(
                name="cdt_2",
                link=XpansionLink(area_from="at", area_to="be"),
                annual_cost_per_mw=156,
                max_units=7,
                unit_size=19,
            ),
            command_context=command_context,
            study_version=STUDY_VERSION_8_7,
        )
        output = cmd.apply(study_dao=dao)
        assert output.status, output.message

        candidates_path = empty_study.config.study_path / "user" / "expansion" / "candidates.ini"
        assert (
            candidates_path.read_text()
            == """[1]
name = cdt_1
link = at - be
annual-cost-per-mw = 12.0
max-investment = 100.0

[2]
name = cdt_2
link = at - be
annual-cost-per-mw = 156.0
unit-size = 19.0
max-units = 7

"""
        )

        # Updates one
        cmd = ReplaceXpansionCandidate(
            candidate_name="cdt_1",
            properties=XpansionCandidateCreation(
                name="cdt_1",
                link=XpansionLink(area_from="at", area_to="be"),
                annual_cost_per_mw=30,
                max_investment=100,
                direct_link_profile="capa1.txt",
            ),
            command_context=command_context,
            study_version=STUDY_VERSION_8_7,
        )
        output = cmd.apply(study_dao=dao)
        assert output.status, output.message
        assert (
            candidates_path.read_text()
            == """[1]
name = cdt_1
link = at - be
annual-cost-per-mw = 30.0
max-investment = 100.0
direct-link-profile = capa1.txt

[2]
name = cdt_2
link = at - be
annual-cost-per-mw = 156.0
unit-size = 19.0
max-units = 7

"""
        )

        # Removes one and assert the other still exist
        cmd = RemoveXpansionCandidate(
            candidate_name="cdt_1",
            command_context=command_context,
            study_version=STUDY_VERSION_8_7,
        )
        output = cmd.apply(study_dao=dao)
        assert output.status, output.message
        assert (
            candidates_path.read_text()
            == """[1]
name = cdt_2
link = at - be
annual-cost-per-mw = 156.0
unit-size = 19.0
max-units = 7

"""
        )

    def test_error_cases(self, empty_study_870: FileStudy, command_context: CommandContext) -> None:
        empty_study = empty_study_870
        dao = self.set_up(empty_study, command_context)
        empty_study.config.study_id = "study_id"

        # Wrongly formatted candidates
        with pytest.raises(ValidationError, match="Field required"):
            XpansionCandidate.model_validate({"name": "cdt_1", "link": "at - be"})

        with pytest.raises(
            BadCandidateFormatError,
            match=re.escape(
                "The candidate is not well formatted.\nIt should either contain max-investment or (max-units and unit-size)."
            ),
        ):
            candidate = XpansionCandidate(
                name="cdt_1", link=XpansionLink(area_from="at", area_to="be"), annual_cost_per_mw=12
            )
            validate_xpansion_candidate(candidate)

        with pytest.raises(WrongLinkFormatError, match="The link must be in the format 'area1 - area2'"):
            XpansionCandidate.model_validate({"name": "cdt_1", "link": "fake link"})

        with pytest.raises(WrongLinkFormatError, match="The link must be in the format 'area1 - area2'"):
            XpansionCandidate.model_validate(
                {"name": "cdt_1", "link": {"area_from": "be", "area_to": "at"}, "annual_cost_per_mw": 12}
            )

        reversed_link = XpansionCandidate(
            name="cdt_1", link=XpansionLink(area_from="be", area_to="at"), annual_cost_per_mw=12
        )
        assert reversed_link.link == XpansionLink(area_from="at", area_to="be")

        # Create a candidate on a fake area
        cdt = XpansionCandidateCreation(
            name="cdt_1", link=XpansionLink(area_from="fake", area_to="link"), annual_cost_per_mw=12, max_investment=100
        )
        cmd: ICommand = CreateXpansionCandidate(
            candidate=cdt, command_context=command_context, study_version=STUDY_VERSION_8_7
        )
        output = cmd.apply(study_dao=dao)
        assert output.status is False
        assert "Area is not found: 'fake'" in output.message

        # Create a candidate on a fake link
        cdt = XpansionCandidateCreation(
            name="cdt_1", link=XpansionLink(area_from="at", area_to="fake"), annual_cost_per_mw=12, max_investment=100
        )
        cmd = CreateXpansionCandidate(candidate=cdt, command_context=command_context, study_version=STUDY_VERSION_8_7)
        output = cmd.apply(study_dao=dao)
        assert output.status is False
        assert "The link from 'at' to 'fake' not found" in output.message

        # Create a candidate with a fake capa registered
        cdt = XpansionCandidateCreation(
            name="cdt_1",
            link=XpansionLink(area_from="at", area_to="be"),
            annual_cost_per_mw=12,
            max_investment=100,
            direct_link_profile="fake_capa",
        )
        cmd = CreateXpansionCandidate(candidate=cdt, command_context=command_context, study_version=STUDY_VERSION_8_7)
        output = cmd.apply(study_dao=dao)
        assert output.status is False
        assert "The 'direct_link_profile' file 'fake_capa' does not exist" in output.message

        # Create a candidate with an already taken name
        cmd = CreateXpansionCandidate(
            candidate=XpansionCandidateCreation(
                name="cdt_1", link=XpansionLink(area_from="at", area_to="be"), annual_cost_per_mw=12, max_investment=100
            ),
            command_context=command_context,
            study_version=STUDY_VERSION_8_7,
        )
        output = cmd.apply(study_dao=dao)
        assert output.status, output.message

        cmd = CreateXpansionCandidate(
            candidate=XpansionCandidateCreation(
                name="cdt_1", link=XpansionLink(area_from="at", area_to="be"), annual_cost_per_mw=12, max_investment=100
            ),
            command_context=command_context,
            study_version=STUDY_VERSION_8_7,
        )
        output = cmd.apply(study_dao=dao)
        assert output.status is False
        assert "The candidate 'cdt_1' already exists" in output.message

        # Rename a candidate with an already taken name
        cmd = CreateXpansionCandidate(
            candidate=XpansionCandidateCreation(
                name="cdt_2", link=XpansionLink(area_from="at", area_to="be"), annual_cost_per_mw=12, max_investment=100
            ),
            command_context=command_context,
            study_version=STUDY_VERSION_8_7,
        )
        output = cmd.apply(study_dao=dao)
        assert output.status, output.message

        cmd = ReplaceXpansionCandidate(
            candidate_name="cdt_1",
            properties=XpansionCandidateCreation(
                name="cdt_2", link=XpansionLink(area_from="at", area_to="be"), annual_cost_per_mw=30, max_investment=100
            ),
            command_context=command_context,
            study_version=STUDY_VERSION_8_7,
        )
        output = cmd.apply(study_dao=dao)
        assert output.status is False
        assert "The candidate 'cdt_2' already exists" in output.message

        # Removes a candidate that doesn't exist
        cmd = RemoveXpansionCandidate(
            candidate_name="fake_name",
            command_context=command_context,
            study_version=STUDY_VERSION_8_7,
        )
        output = cmd.apply(study_dao=dao)
        assert output.status is False
        assert "The candidate 'fake_name' does not exist" in output.message

        # Create a sensitivity config referencing the candidate `cdt_1`
        expansion_path = empty_study.config.study_path / "user" / "expansion"
        (expansion_path / "sensitivity").mkdir()
        with open(expansion_path / "sensitivity" / "sensitivity_in.json", "w") as f:
            f.write('{"projection": ["cdt_1"]}')

        # Rename a candidate referenced in the sensitivity config
        cmd = ReplaceXpansionCandidate(
            candidate_name="cdt_1",
            properties=XpansionCandidateCreation(
                name="cdt_3", link=XpansionLink(area_from="at", area_to="be"), annual_cost_per_mw=30, max_investment=100
            ),
            command_context=command_context,
            study_version=STUDY_VERSION_8_7,
        )
        output = cmd.apply(study_dao=dao)
        assert output.status is False
        expected_msg = (
            "You cannot delete the candidate cdt_1 in study 'study_id'. It is referenced in the sensitivity config."
        )
        assert expected_msg in output.message

        # Remove a candidate referenced in the sensitivity config
        cmd = RemoveXpansionCandidate(
            candidate_name="cdt_1",
            command_context=command_context,
            study_version=STUDY_VERSION_8_7,
        )
        output = cmd.apply(study_dao=dao)
        assert output.status is False
        assert expected_msg in output.message
