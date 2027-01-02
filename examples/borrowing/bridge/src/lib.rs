#[cfg_attr(blood, blood::visible)]
// site: longer
pub fn longer<'a>(x: &'a str, y: &'a str) -> &'a str { // site-part: result "-> &'a str {"
    if x.len() >= y.len() { x } else { y } // site-part: returns "{ x } else { y }" // site-part: x "{ x }" // site-part: y "{ y }"
}
// site: end
