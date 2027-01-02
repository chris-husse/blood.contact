# What a reader types, from nothing to a first program. `just example start` runs it in an empty home directory, with the
# compiler under test as `blood`. With RELEASE_TEST=1 it downloads $RELEASE first, and the rest runs with that one.
if [[ ${RELEASE_TEST:-} == 1 ]]; then
    # site: install
    curl -fsSL https://github.com/chris-husse-official/blood.contact/releases/download/$RELEASE/install.sh | sh # site-part: url "https://github.com/chris-husse-official/blood.contact/releases/download/$RELEASE/install.sh"
    # site: end
    export PATH="$HOME/.blood-rust/bin:$PATH"
    # It has a std store of its own.
    unset BLOOD_STD_STORE
fi

blood new start
# This example is what `blood new` makes.
for file in package.blood main.blood; do diff "$(dirname "$0")/$file" "start/$file"; done
cd start
blood check
blood test
blood run
