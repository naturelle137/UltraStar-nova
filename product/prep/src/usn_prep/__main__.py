# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
import sys

from usn_prep.parent import tie_to_parent

tie_to_parent()  # before the worker's imports: the numeric libraries start threads on import

from usn_prep.worker import main  # noqa: E402

sys.exit(main())
