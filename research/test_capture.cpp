// Standalone C++20 check for SKSE / Present / graph callback interleavings.
#include "../native/capture_gate.h"
#include <stdexcept>

using Gate = desktop::CaptureGate;

void check(bool ok, const char* message)
{
    if (!ok) throw std::runtime_error(message);
}

int main()
{
    const auto epoch = Gate::generation.load();
    {
        Gate running;
        check(bool(running), "first capture was blocked");
        Gate::invalidate(true);  // PreLoadGame
        check(!Gate{} && !Gate::tryRotate(), "admitted a new reader during load");
        Gate::close();
        Gate::acknowledgeReset();
        check(!Gate::drained(), "recycled during a graph callback");
    }
    check(!Gate::drained(), "reopened before PostLoadGame");
    Gate::loaded();
    check(Gate::drained() && Gate::generation != epoch, "stale queued task still eligible");
    Gate::resume();

    // The last graph update can outlive the load notification pair.
    {
        Gate running;
        Gate::invalidate(true);
        Gate::loaded();
        Gate::close();
        Gate::acknowledgeReset();
        check(!Gate::drained(), "PostLoadGame discarded an outstanding reader");
    }
    check(Gate::drained(), "last reader did not release its capture");
    Gate::resume();

    // Load finishes while F6 is opening a catalog, with no Present in between.
    Gate::close();
    Gate::invalidate(true);
    Gate::loaded();
    Gate::resume();
    check(Gate::changingWorld() && !Gate{}, "tool activation lost a pending reset");
    Gate::close();
    Gate::acknowledgeReset();
    check(Gate::drained(), "catalog never retired");
    Gate::resume();

    check(Gate::tryRotate(), "history could not rotate");
    Gate::invalidate(false);  // NewGame has no matching PostLoadGame.
    Gate::endRotation();
    check(!Gate{}, "history refresh reopened the previous world");
    Gate::close();
    Gate::acknowledgeReset();
    check(Gate::drained(), "NewGame waited for a load message");
    Gate::resume();
    check(bool(Gate{}), "fresh capture stayed closed");
}
