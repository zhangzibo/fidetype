using System;
using System.ComponentModel;
using System.Diagnostics;
using System.IO;
using System.Reflection;

internal static class WindowsLauncher
{
    // Forward the original Windows argument string after argv[0]. Rebuilding it
    // from Main's parsed arguments can change quotes and trailing backslashes.
    private static string ArgumentTail(string commandLine)
    {
        bool quoted = false;
        for (int i = 0; i < commandLine.Length; i++)
        {
            char c = commandLine[i];
            if (c == '"')
                quoted = !quoted;
            else if (!quoted && (c == ' ' || c == '\t'))
                return commandLine.Substring(i);
        }
        return "";
    }

    private static int Main()
    {
        string launcher = Assembly.GetExecutingAssembly().Location;
        string module;
        switch (Path.GetFileNameWithoutExtension(launcher).ToLowerInvariant())
        {
            case "fidetype": module = "fidetype"; break;
            case "fidetype-collector": module = "fidetype.collector"; break;
            case "nts-conform": module = "fidetype.conformance.nts_conform"; break;
            default:
                Console.Error.WriteLine("Unknown Fidetype launcher name.");
                return 1;
        }
        string python = Path.GetFullPath(Path.Combine(Path.GetDirectoryName(launcher),
                                                      @"..\runtime\python.exe"));
        var start = new ProcessStartInfo(python, "-I -m " + module + ArgumentTail(Environment.CommandLine));
        start.UseShellExecute = false;
        // Both processes receive console interrupts. Let Python handle the signal
        // and finish cleanup before the invoking shell receives its exit code.
        Console.CancelKeyPress += delegate(object sender, ConsoleCancelEventArgs e) { e.Cancel = true; };
        try
        {
            using (Process child = Process.Start(start))
            {
                child.WaitForExit();
                return child.ExitCode;
            }
        }
        catch (Win32Exception error)
        {
            Console.Error.WriteLine("Could not start the bundled Python: " + error.Message);
            return 1;
        }
    }
}
