# NXFusion component notices

NXFusion's own desktop interface, local workflow management, overlay patches and diagnostics are separate from its external build dependencies. NXFusion is not affiliated with Apple or Nintendo.

- nxnative — seedds; MIT. Pinned Mac engine: https://github.com/seedds/nxnative/tree/efdac60a0a3c5d03c83af4bf2bbbf4cfc6629cac . The included UPSTREAM-LICENSE.txt retains the upstream notice for the source overlay.
- NX2Apple — seedds, jhaizhou, LNPANDY and NX2Apple contributors; MIT. Pinned Windows adapter: https://github.com/LNPANDY/NX2Apple/tree/bb30093f6595aeec937241e0b63301a5bca9cd81 . Its original LICENSE remains in the separately downloaded checkout. The Windows adapter is not an independently authored NXFusion compiler.
- NX18 — kencalx and contributors; MIT. Optional cloud build backend: https://github.com/kencalx/NX18 . Its license is retained in its upstream checkout.
- Qt for Python (PySide6) and other dependencies retain their respective licenses; https://www.qt.io/licensing/ . Distribution must follow the applicable license terms.
- SteamGridDB — optional artwork service; https://www.steamgriddb.com/ . Artwork is not bundled; it is fetched by the user.

Apple's SDK and Metal tools are separately supplied by the user under their applicable terms. No game files or console keys are distributed by this project.

The separate newer Mac profile route uses nxnative revision `ba97cd07c1fa52eec29a8476a1e49ef9a268e562` under the same upstream MIT license. It is not a rebased NXFusion overlay.
