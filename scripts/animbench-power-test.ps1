# Temporary diagnostic from animbench 0.2.2, to be removed once 0.2.2 is released.
# Reads the Windows power state the way animbench 0.2.2 will (energy saver from
# four sources, active power plan); it only writes a helper DLL to %TEMP%.
# Run in Windows PowerShell 5.1:
#   powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\animbench-power-test.ps1
[Console]::OutputEncoding = [Text.Encoding]::UTF8
Get-CimInstance Win32_Battery | Format-List EstimatedChargeRemaining,BatteryStatus
try { 'EnergySaverStatus : ' + [Windows.System.Power.PowerManager,Windows.System.Power,ContentType=WindowsRuntime]::EnergySaverStatus } catch {}
$helper = @'
using System;
using System.Runtime.InteropServices;
using System.Text;
using System.Threading;
public static class AnimbenchPower {
  [StructLayout(LayoutKind.Sequential)]
  struct SystemPowerStatus { public byte AcLineStatus; public byte BatteryFlag; public byte BatteryLifePercent; public byte SystemStatusFlag; public uint BatteryLifeTime; public uint BatteryFullLifeTime; }
  [DllImport("kernel32.dll")] static extern bool GetSystemPowerStatus(out SystemPowerStatus status);
  public static int StatusFlag() { SystemPowerStatus status; return GetSystemPowerStatus(out status) ? status.SystemStatusFlag : -1; }

  [UnmanagedFunctionPointer(CallingConvention.StdCall)] delegate uint SettingCallback(IntPtr context, uint type, IntPtr setting);
  [StructLayout(LayoutKind.Sequential)] struct Subscription { public SettingCallback Callback; public IntPtr Context; }
  [DllImport("powrprof.dll")] static extern uint PowerSettingRegisterNotification(ref Guid setting, uint flags, ref Subscription recipient, out IntPtr handle);
  [DllImport("powrprof.dll")] static extern uint PowerSettingUnregisterNotification(IntPtr handle);
  public static int EnergySaver() {
    int result = -1; var done = new ManualResetEvent(false);
    SettingCallback callback = (context, type, setting) => {
      // POWERBROADCAST_SETTING: the setting's GUID, the data length, the data.
      if (type == 0x8013 && setting != IntPtr.Zero && Marshal.ReadInt32(setting, 16) >= 4) { result = Marshal.ReadInt32(setting, 20); done.Set(); }
      return 0;
    };
    var recipient = new Subscription { Callback = callback, Context = IntPtr.Zero };
    var guid = new Guid("550e8400-e29b-41d4-a716-446655440000");
    IntPtr handle;
    if (PowerSettingRegisterNotification(ref guid, 2, ref recipient, out handle) != 0) return -1;
    done.WaitOne(1000);
    PowerSettingUnregisterNotification(handle);
    GC.KeepAlive(callback);
    return result;
  }

  [UnmanagedFunctionPointer(CallingConvention.StdCall)] delegate void ModeCallback(int mode, IntPtr context);
  [DllImport("powrprof.dll")] static extern int PowerRegisterForEffectivePowerModeNotifications(uint version, ModeCallback callback, IntPtr context, out IntPtr handle);
  [DllImport("powrprof.dll")] static extern int PowerUnregisterFromEffectivePowerModeNotifications(IntPtr handle);
  public static int EffectiveMode() {
    int result = -1; var done = new ManualResetEvent(false);
    ModeCallback callback = (mode, context) => { result = mode; done.Set(); };
    IntPtr handle;
    if (PowerRegisterForEffectivePowerModeNotifications(2, callback, IntPtr.Zero, out handle) != 0 &&
        PowerRegisterForEffectivePowerModeNotifications(1, callback, IntPtr.Zero, out handle) != 0) return -1;
    done.WaitOne(1000);
    PowerUnregisterFromEffectivePowerModeNotifications(handle);
    GC.KeepAlive(callback);
    return result;
  }

  [DllImport("powrprof.dll")] static extern uint PowerGetActiveScheme(IntPtr root, out IntPtr scheme);
  [DllImport("powrprof.dll")] static extern uint PowerReadFriendlyName(IntPtr root, ref Guid scheme, IntPtr subgroup, IntPtr setting, byte[] buffer, ref uint size);
  [DllImport("kernel32.dll")] static extern IntPtr LocalFree(IntPtr memory);
  public static string ActivePlan() {
    IntPtr pointer;
    if (PowerGetActiveScheme(IntPtr.Zero, out pointer) != 0) return null;
    var scheme = (Guid)Marshal.PtrToStructure(pointer, typeof(Guid));
    LocalFree(pointer);
    uint size = 0;
    PowerReadFriendlyName(IntPtr.Zero, ref scheme, IntPtr.Zero, IntPtr.Zero, null, ref size);
    if (size == 0) return scheme.ToString();
    var buffer = new byte[size];
    if (PowerReadFriendlyName(IntPtr.Zero, ref scheme, IntPtr.Zero, IntPtr.Zero, buffer, ref size) != 0) return scheme.ToString();
    return scheme.ToString() + " " + Encoding.Unicode.GetString(buffer).TrimEnd((char)0);
  }
}
'@
try {
  $dll = Join-Path $env:TEMP 'animbench-power-21991a9d858e.dll'
  if (-not (Test-Path $dll)) { Add-Type -TypeDefinition $helper -OutputAssembly $dll -OutputType Library -ErrorAction Stop }
  try { Add-Type -Path $dll -ErrorAction Stop } catch { Remove-Item $dll -ErrorAction SilentlyContinue; throw }
  'SystemStatusFlag : ' + [AnimbenchPower]::StatusFlag()
  'EnergySaverLevel : ' + [AnimbenchPower]::EnergySaver()
  'EffectivePowerMode : ' + [AnimbenchPower]::EffectiveMode()
  'ActivePlan : ' + [AnimbenchPower]::ActivePlan()
} catch { 'HelperError : ' + $_.Exception.Message }
try { $plan = Get-CimInstance -Namespace root\cimv2\power -ClassName Win32_PowerPlan -Filter 'IsActive=True' -ErrorAction Stop; 'PowerPlanName : ' + $plan.ElementName; 'PowerPlanId : ' + $plan.InstanceID } catch {}
try { 'ActiveScheme : ' + (powercfg /getactivescheme) } catch {}
try { $modes = Get-ItemProperty 'HKLM:\SYSTEM\CurrentControlSet\Control\Power\User\PowerSchemes' -ErrorAction Stop; 'OverlayAc : ' + $modes.ActiveOverlayAcPowerScheme; 'OverlayDc : ' + $modes.ActiveOverlayDcPowerScheme } catch {}
