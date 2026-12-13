using System;
using UnityEngine;

namespace OpenGameInterface {
public sealed class RawPad {
    public short[] axes;
    public bool[] buttons;
    public byte[] hats;
    public RawPad(int axes,int buttons,int hats){
        this.axes=new short[Mathf.Clamp(axes,0,256)];this.buttons=new bool[Mathf.Clamp(buttons,0,256)];this.hats=new byte[Mathf.Clamp(hats,0,32)];
    }
    public RawPad Copy(){
        var r=new RawPad(axes.Length,buttons.Length,hats.Length);
        Array.Copy(axes,r.axes,axes.Length);Array.Copy(buttons,r.buttons,buttons.Length);Array.Copy(hats,r.hats,hats.Length);return r;
    }
}
[Serializable] public struct ControlBinding {
    public int kind,index,direction,rest;
    public const int Button=1,Hat=2,Axis=3,Unbound=4;
    static readonly string[] arrows={"","↑","→","","↓","","","","←"};
    public string Name {
        get{
            if(kind==Button)return "Button "+(index+1);
            if(kind==Axis)return "Axis "+(index+1)+(direction>0?" +":" −");
            if(kind==Hat)return "Hat "+(index+1)+" "+(direction>=0&&direction<arrows.Length?arrows[direction]:"");
            if(kind==Unbound)return "Unassigned";
            return "Device default";
        }
    }
    public float Value(RawPad raw){
        if(index<0)return 0;
        if(kind==Button)return index<raw.buttons.Length&&raw.buttons[index]?1:0;
        if(kind==Hat)return index<raw.hats.Length&&(raw.hats[index]&direction)!=0?1:0;
        if(kind!=Axis||index>=raw.axes.Length)return 0;
        int displacement=raw.axes[index]-rest;
        int extent=displacement<0?32768+rest:32767-rest;
        return Mathf.Clamp(displacement/(float)Mathf.Max(extent,1)*direction,-1,1);
    }
    public static bool Learn(RawPad rest,RawPad now,bool allowButtons,out ControlBinding learned){
        if(rest.axes.Length!=now.axes.Length || rest.buttons.Length!=now.buttons.Length || rest.hats.Length!=now.hats.Length) throw new ArgumentException("Input layout changed during learning.");
        learned=default;
        if(allowButtons){
            for(int i=0;i<now.buttons.Length;i++)if(!rest.buttons[i]&&now.buttons[i]){
                learned=new ControlBinding{kind=Button,index=i,direction=1};return true;
            }
            for(int i=0;i<now.hats.Length;i++)for(int bit=1;bit<=8;bit*=2)
                if((rest.hats[i]&bit)==0&&(now.hats[i]&bit)!=0){learned=new ControlBinding{kind=Hat,index=i,direction=bit};return true;}
        }
        int maximum=13000;
        for(int i=0;i<now.axes.Length;i++){
            int diff=now.axes[i]-rest.axes[i];
            if(Math.Abs(diff)<=maximum)continue;
            maximum=Math.Abs(diff);learned=new ControlBinding{kind=Axis,index=i,direction=diff<0?-1:1,rest=rest.axes[i]};
        }
        return learned.kind!=0;
    }
}
}
