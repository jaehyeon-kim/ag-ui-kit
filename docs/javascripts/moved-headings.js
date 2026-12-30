// Opens the page of a widget or a command for an address of the former single page, such
// as components/widgets/#table or cli/#ag-ui-kit-run. The server never sees the part after
// the #, so no redirect can do it.
// The overview gives each link the id of the old heading and the class "moved".
function openMovedHeading() {
  var target = document.getElementById(decodeURIComponent(location.hash.slice(1)));
  if (target && target.matches("a.moved")) {
    location.replace(target.href);
  }
}
document$.subscribe(openMovedHeading);
window.addEventListener("hashchange", openMovedHeading);
