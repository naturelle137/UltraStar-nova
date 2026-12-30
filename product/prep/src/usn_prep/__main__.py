# SPDX-FileCopyrightText: 2026 naturelle137 and UltraStar nova contributors
# SPDX-License-Identifier: EUPL-1.2
import sys

from usn_prep.parent import tie_to_parent

tie_to_parent()  # before the worker's imports: the numeric libraries start threads on import

if sys.argv[1:2] == [
    "mood-features"
]:  # numpy only: the worker's imports would cost more than the run
    from usn_prep import mood

    sys.exit(mood.main(sys.argv[2:]))

from usn_prep.worker import main  # noqa: E402

sys.exit(main())
