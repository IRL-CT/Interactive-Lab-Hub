// Generated from ../map-geometry.json by tools/build-map.cjs.
window.MapGeometry = {
  "version": "paper-maze-v1",
  "dimensions": {
    "width": 800,
    "height": 450
  },
  "pathWidth": 80,
  "playerRadius": 12,
  "start": {
    "x": 65,
    "y": 350
  },
  "checkpoints": [
    {
      "id": 1,
      "x": 275,
      "y": 155
    },
    {
      "id": 2,
      "x": 550,
      "y": 165
    }
  ],
  "exit": {
    "x": 735,
    "y": 315
  },
  "segments": [
    {
      "id": 0,
      "start": [
        65,
        350
      ],
      "curves": [
        {
          "c1": [
            170,
            350
          ],
          "c2": [
            125,
            155
          ],
          "end": [
            275,
            155
          ]
        }
      ]
    },
    {
      "id": 1,
      "start": [
        275,
        155
      ],
      "curves": [
        {
          "c1": [
            350,
            155
          ],
          "c2": [
            325,
            330
          ],
          "end": [
            405,
            330
          ]
        },
        {
          "c1": [
            485,
            330
          ],
          "c2": [
            475,
            165
          ],
          "end": [
            550,
            165
          ]
        }
      ]
    },
    {
      "id": 2,
      "start": [
        550,
        165
      ],
      "curves": [
        {
          "c1": [
            635,
            165
          ],
          "c2": [
            610,
            315
          ],
          "end": [
            735,
            315
          ]
        }
      ]
    }
  ]
};
