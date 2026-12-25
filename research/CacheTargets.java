// Focused analysis for the workspace's private, headless Ghidra project.
// @category Skyrim
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.ArrayList;
import ghidra.app.decompiler.DecompInterface;
import ghidra.app.script.GhidraScript;
import ghidra.program.model.listing.Function;
import ghidra.program.model.symbol.SourceType;

public class CacheTargets extends GhidraScript {
    @Override public void run() throws Exception {
        if (!"30af638e6b0fa0d310985eb71e97e77bd5a0c3b22a6bf47baffcd59ed1a12ac7"
                .equalsIgnoreCase(currentProgram.getExecutableSHA256())) {
            throw new IllegalStateException("Expected the pinned unpacked 1.7.104 PE");
        }
        var args = getScriptArgs();
        var functions = new ArrayList<Function>();
        var lines = Files.readAllLines(Path.of(args[0]));
        for (String line : lines.subList(1, lines.size())) {
            String[] fields = line.split("\t");
            var address = currentProgram.getImageBase().add(Long.decode(fields[1]));
            String name = "HLE_" + fields[3] + "_AE" + fields[0];
            if (!fields[2].equals("code")) {
                if (getSymbolAt(address) == null) createLabel(address, name, true);
                continue;
            }
            Function f = getFunctionAt(address);
            if (f == null) {
                disassemble(address);
                f = createFunction(address, name);
            }
            if (f == null) throw new IllegalStateException("Check function boundary: " + name);
            if (f.getSymbol().getSource() == SourceType.DEFAULT)
                f.setName(name, SourceType.ANALYSIS);
            functions.add(f);
        }
        var decompiler = new DecompInterface();
        try {
            if (!decompiler.openProgram(currentProgram)) throw new IllegalStateException("Cannot open program");
            for (Function f : functions) {
                var result = decompiler.decompileFunction(f, 30, monitor);
                if (!result.decompileCompleted()) throw new IllegalStateException(result.getErrorMessage());
                Files.writeString(Path.of(args[1], f.getEntryPoint() + ".c"), result.getDecompiledFunction().getC());
                println("Analyzed " + f.getEntryPoint() + " " + f.getName());
            }
        } finally {
            decompiler.dispose();
        }
    }
}
