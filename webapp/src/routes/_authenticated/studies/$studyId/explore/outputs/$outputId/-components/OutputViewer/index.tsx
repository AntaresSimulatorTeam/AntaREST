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

import { isQueryListItemOptimistic } from "@/queries/utils";
import { Navigate, useMatch } from "@tanstack/react-router";
import useOutput from "../../-hooks/useOutput";
import { outputRoute } from "../../-searchParams";
import GemsOutput from "../GemsOutput";
import LegacyOutput from "../LegacyOutput";
import OutputWorkspace from "../OutputWorkspace";

function OutputViewer() {
  const { studyId, outputId } = outputRoute.useParams();
  const showFiles = !!useMatch({
    from: "/_authenticated/studies/$studyId/explore/outputs/$outputId/files/",
    shouldThrow: false,
  });
  const output = useOutput({ studyId, outputId });

  ////////////////////////////////////////////////////////////////
  // JSX
  ////////////////////////////////////////////////////////////////

  if (output.archived || isQueryListItemOptimistic(output)) {
    return <Navigate to="/studies/$studyId/explore/outputs" params={{ studyId }} replace />;
  }

  if (output.outputType === "GEMS_VIEWS") {
    return (
      <GemsOutput
        key={`${studyId}/${output.id}`}
        studyId={studyId}
        outputId={output.id}
        outputName={output.name || output.id}
        showFiles={showFiles}
      />
    );
  }

  if (showFiles) {
    return (
      <Navigate
        to="/studies/$studyId/explore/outputs/$outputId"
        params={{ studyId, outputId }}
        replace
      />
    );
  }

  return (
    <OutputWorkspace studyId={studyId} outputName={output.name || output.id}>
      <LegacyOutput key={`${studyId}/${output.id}`} studyId={studyId} output={output} />
    </OutputWorkspace>
  );
}

export default OutputViewer;
