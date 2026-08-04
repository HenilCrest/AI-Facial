import { renderHook } from "@testing-library/react";
import { useHasMounted } from "../useHasMounted";

describe("useHasMounted", () => {
  it("reports mounted on the client", () => {
    const { result } = renderHook(() => useHasMounted());

    expect(result.current).toBe(true);
  });
});
