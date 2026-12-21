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

import { Box } from "@mui/material";
import { useQuery } from "@tanstack/react-query";
import { useEffect, useState } from "react";
import ContentStatus from "./ContentStatus";
import type { ViewerProps } from "./types";
import ViewerHeader from "./ViewerHeader";

function ImageViewer({ item, contentQueryOptions, actions, onDownload }: ViewerProps) {
  const query = useQuery(contentQueryOptions);
  const [imageUrl, setImageUrl] = useState<string | null>(null);

  useEffect(() => {
    const data = query.data;

    if (!data) {
      return;
    }

    // The server sends files as `application/octet-stream`. Browsers detect most image
    // formats from the bytes, except SVG, which needs its MIME type to be displayed.
    // Display SVG files with a data URL, not a blob URL: a data URL has an opaque origin,
    // so a scripted SVG opened in a new tab cannot access the app.
    if (item.name.toLowerCase().endsWith(".svg")) {
      // Prevent race condition when the file changes before the text is read
      let active = true;

      data.text().then((text) => {
        if (active) {
          setImageUrl(`data:image/svg+xml;charset=utf-8,${encodeURIComponent(text)}`);
        }
      });

      return () => {
        active = false;
      };
    }

    const url = URL.createObjectURL(data);

    setImageUrl(url);

    return () => {
      URL.revokeObjectURL(url);
    };
  }, [query.data, item.name]);

  ////////////////////////////////////////////////////////////////
  // JSX
  ////////////////////////////////////////////////////////////////

  return (
    <>
      <ViewerHeader name={item.name} onDownload={onDownload}>
        {actions}
      </ViewerHeader>
      {imageUrl ? (
        <Box
          component="img"
          src={imageUrl}
          alt={item.name}
          sx={{ objectFit: "contain", overflow: "auto", minHeight: 0 }}
        />
      ) : (
        <ContentStatus query={query} />
      )}
    </>
  );
}

export default ImageViewer;
