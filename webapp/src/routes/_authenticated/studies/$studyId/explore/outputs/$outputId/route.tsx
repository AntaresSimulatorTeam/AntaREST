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
import { buildKey } from "@/utils/reactUtils";
import { createFileRoute, Navigate, useMatch } from "@tanstack/react-router";
import GemsOutput from "./-components/GemsOutput";
import LegacyOutput from "./-components/LegacyOutput";
import OutputWorkspace from "./-components/OutputWorkspace";
import useOutput from "./-hooks/useOutput";
import { searchSchema } from "./-searchParams";

export const Route = createFileRoute("/_authenticated/studies/$studyId/explore/outputs/$outputId")({
  validateSearch: searchSchema,
  component: OutputViewer,
});

function OutputViewer() {
  const params = Route.useParams();
  const { studyId, outputId } = params;
  const output = useOutput({ studyId, outputId });

  const showFiles = !!useMatch({
    from: "/_authenticated/studies/$studyId/explore/outputs/$outputId/files/",
    shouldThrow: false,
  });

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
        output={output}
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
      <LegacyOutput key={buildKey(params)} studyId={studyId} output={output} />
    </OutputWorkspace>
  );
}
