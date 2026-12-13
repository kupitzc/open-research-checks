using System;
using System.IO;
using UnityEngine;

namespace OpenGameInterface {
[Serializable] public sealed class RegionRecord {
    public int extractions;
    public float bestSeconds;
    public int duoExtractions;
    public float lastSeconds;
    public int squadsReturned,largestFireteam,nightReturns;
    public int[] contractReturns=new int[3];
    public float[] contractFastest=new float[3];
    public int ContractsCleared{get{int n=0;foreach(int returns in contractReturns)if(returns>0)n++;return n;}}
    internal void RestoreContractSlots(){
        if(contractReturns==null||contractReturns.Length!=3)Array.Resize(ref contractReturns,3);
        if(contractFastest==null||contractFastest.Length!=3)Array.Resize(ref contractFastest,3);
    }
}
[Serializable] public sealed class ProgressJournal {
    public int version = 1;
    public RegionRecord[] fronts = { new RegionRecord(), new RegionRecord(), new RegionRecord() };
    [NonSerialized] public string saveMessage;
    [NonSerialized] public bool justCompletedCampaign;
    [NonSerialized] string path;
    [NonSerialized] bool recoveredBackup;
    public RegionRecord For(int region) => fronts[region];
    public int Cleared { get { int n=0; foreach(var front in fronts) if(front.extractions>0)n++; return n; } }
    static ProgressJournal Read(string file) {
        if(!File.Exists(file)) return null;
        var data=JsonUtility.FromJson<ProgressJournal>(File.ReadAllText(file));
        if(data==null || data.version!=1 || data.fronts==null || data.fronts.Length!=3)throw new InvalidDataException("Operation journal format");
        foreach(var front in data.fronts) if(front==null || front.extractions<0 || front.bestSeconds<0 || float.IsInfinity(front.bestSeconds) || float.IsNaN(front.bestSeconds))throw new InvalidDataException("Operation record");
        foreach(var front in data.fronts)front.RestoreContractSlots();
        return data;
    }
    public static ProgressJournal Load(string root) {
        string path=Path.Combine(root,"open-progress-v1.json"); ProgressJournal data=null;
        foreach(var file in new[]{path,path+".bak"}) {
            try { data=Read(file); if(data!=null){data.recoveredBackup=file!=path;break;} }
            catch(Exception ex) { Debug.LogWarning("Operation record unavailable: "+ex.GetType().Name); }
        }
        if(data==null)data=new ProgressJournal(); data.path=path;return data;
    }
    public void Complete(int region,float elapsed,bool duo=false,int contract=-1,int fireteam=1,bool night=false) {
        if (region < 0 || region >= fronts.Length || (float.IsNaN(elapsed) || float.IsInfinity(elapsed)) || elapsed < 0) throw new ArgumentOutOfRangeException();
        var front=For(region);bool lastNewFront=front.extractions==0&&Cleared==2;front.extractions++;justCompletedCampaign=lastNewFront;front.bestSeconds=front.bestSeconds<=0?elapsed:Mathf.Min(front.bestSeconds,elapsed);
        front.lastSeconds=elapsed;
        if(duo){front.duoExtractions++;front.squadsReturned++;}
        front.largestFireteam=Mathf.Max(front.largestFireteam,fireteam);
        if(night)front.nightReturns++;
        if(contract>=0&&contract<3){
            front.RestoreContractSlots();front.contractReturns[contract]++;
            float best=front.contractFastest[contract];
            front.contractFastest[contract]=best>0?Mathf.Min(best,elapsed):elapsed;
        }
        string next=path+".tmp";
        try {
            File.WriteAllText(next,JsonUtility.ToJson(this,true));
            if(File.Exists(path))File.Replace(next,path,recoveredBackup?null:path+".bak");else File.Move(next,path);
            recoveredBackup=false;
            saveMessage="Service record saved";
        } catch(Exception ex) {saveMessage="Operation cleared this session • record could not be saved";Debug.LogWarning(saveMessage+": "+ex.GetType().Name);}
    }
    public static string TimeText(float seconds) {int n=Mathf.FloorToInt(seconds);return (n/60).ToString("00")+":"+(n%60).ToString("00");}
}
}
