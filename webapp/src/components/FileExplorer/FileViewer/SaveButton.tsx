/**
 * Copyright (c) 2026, RTE (https://www.rte-france.com)
 *
 * See AUTHORS.txt
 *
 * This Source Code Form is subject to the terms of the Mozilla Public
 * License, v. 2.0. If a copy of the MPL was not distributed with this
 * file, You can obtain one at http://mozilla.org/MPL/2.0/.
 *
 * SPDX-License-Identifier: MPL-2.0
 *
 * This file is part of the Antares project.
 */

import SaveIcon from "@mui/icons-material/Save";
import { Button, Divider } from "@mui/material";
import { useTranslation } from "react-i18next";

interface Props {
  isDirty: boolean;
  isSaving: boolean;
  onClick: VoidFunction;
  /** Adds a divider after the button, to separate it from the next actions. */
  divider?: boolean;
}

function SaveButton({ isDirty, isSaving, onClick, divider }: Props) {
  const { t } = useTranslation();

  return (
    <>
      <Button
        startIcon={<SaveIcon />}
        variant="contained"
        onClick={onClick}
        disabled={!isDirty || isSaving}
        loading={isSaving}
        loadingPosition="start"
      >
        {t("global.save")}
      </Button>
      {divider && <Divider orientation="vertical" flexItem />}
    </>
  );
}

export default SaveButton;
