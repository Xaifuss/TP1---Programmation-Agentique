#let diag-fig(
  body,
  caption,
  width: 100%,
  scale-factor: 90%,
  placement: none,
) = figure(
  block(
    width: width,
    align(center)[
      #scale(
        x: scale-factor,
        y: scale-factor,
        reflow: true,
        body,
      )
    ],
    //fill: rgb("#ca1a1a")
  ),
  caption: caption,
  placement: placement,
  supplement: [Fig.],
  kind: auto,
)
