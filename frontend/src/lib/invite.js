/** The room code in an invite link such as /#join/AB12C, or "" for any other address. */
export function invitedCode() {
  const [, code] = window.location.hash.match(/^#join\/([a-z0-9]{5})$/i) ?? [];
  return code ? code.toUpperCase() : "";
}

export const inviteLink = (code) => `${window.location.origin}/#join/${code}`;

/** Open the phone's share sheet, or copy the link. True only if the link was copied. */
export async function sendInvite(code) {
  const url = inviteLink(code);
  // Computers can have a share sheet too, but pasting a link is quicker there.
  if (navigator.share && window.matchMedia("(pointer: coarse)").matches) {
    try {
      await navigator.share({ title: "Antakshri AI", text: `Sing antakshri with me! Room ${code}`, url });
      return false;
    } catch (err) {
      if (err.name === "AbortError") return false; // they closed the share sheet
    }
  }
  try {
    await navigator.clipboard.writeText(url);
    return true;
  } catch {
    return false;
  }
}
