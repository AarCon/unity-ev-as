import os
import struct
import json
import yaml
from argparse import ArgumentParser

import UnityPy
from evAssembler import EvCmdTypeWrapper

from ev_cmd import EvCmdType
from ev_argtype import EvArgType
from ev_work import EvWork
from ev_flag import EvFlag
from ev_sys_flag import EvSysFlag
from text_helpers import write_text_preserving_line_endings

def decode_int(var):
    # Thanks Aldo796
    var = int(var)
    data = float(struct.unpack('!f', struct.pack('!I', var & 0xFFFFFFFF))[0])
    return data

def decode_unity_yaml(sourceFile):
    result = str()
    for lineNumber, line in enumerate(sourceFile.readlines()):
        if line.startswith('--- !u!'):          
            result += '--- ' + line.split(' ')[2] + '\n'   # removes the unnecessary tag, but keep file ID
        else:
            # Just copy the contents...
            result += line
    return result

def parse_ev_script(tree, custom_commands, name=None):
    if "Scripts" not in tree:
        # Not actually an ev_script
        return
    
    compiledScripts = {}
    strList = tree["StrList"]
    strList = [it.encode("ascii", "ignore").decode() for it in strList]
    scripts = tree["Scripts"]
    for script in scripts:
        label = script["Label"]
        compiledCommands = []
        commands = script["Commands"]
        for argDict in commands:
            args = argDict["Arg"]
            if len(args) == 0:
                continue
            arg = args[0]

            try:
                evCmd = EvCmdType(arg["data"])
            except ValueError as exc:
                iValue = arg["data"]
                evCmd = EvCmdTypeWrapper(custom_commands[iValue], iValue)

            args = args[1:]

            argData = []
            for arg in args:
                if arg["argType"] == EvArgType.Value:
                    argVal = decode_int(arg["data"])
                    if int(argVal) == argVal:
                        argVal = str(int(argVal))
                    else:
                        argVal = "{:03f}".format(argVal)
                    argData.append(argVal)
                    continue
                if arg["argType"] == EvArgType.Work:
                    # Work
                    try:
                        evWork = EvWork(int(arg["data"]))
                        argData.append("@{}".format(evWork.name))
                    except ValueError: # Unknown work
                        argData.append("@{}".format(arg["data"]))
                    continue
                if arg["argType"] == EvArgType.Flag:
                    # Flag
                    try:
                        evFlag = EvFlag(int(arg["data"]))
                        argData.append("#{}".format(evFlag.name))
                    except ValueError: # Unknown flag
                        argData.append("#{}".format(arg["data"]))
                    continue
                if arg["argType"] == EvArgType.SysFlag:
                    # Sys Flag
                    try:
                        evSysFlag = EvSysFlag(int(arg["data"]))
                        argData.append("${}".format(evSysFlag.name))                    
                    except ValueError: # Unknown sys flag
                        argData.append("${}".format(arg["data"]))
                    continue                
                if arg["argType"] == EvArgType.String:
                    strIdx = arg["data"]
                    strVal = strList[strIdx]
                    argData.append("'{}'".format(strVal))
                    continue
                argData.append(arg["data"])
            compiledCommands.append("{}({})".format(
                evCmd.name,
                ", ".join([str(arg) for arg in argData])
            ))
        compiledScripts[label] = compiledCommands
    return compiledScripts

def write_ev_script(ofdir, name, compiledScripts):
    if not compiledScripts:
        return
    ofpath = os.path.join(ofdir, "{}.ev".format(name))
    if not os.path.exists(ofdir):
        os.mkdir(ofdir)
    lines = []
    for label, script in compiledScripts.items():
        lines.append("{}:\n{}".format(
            label,
            "\n".join(["\t{}".format(cmd) for cmd in script])
        ))
    data = "\n".join(lines)
    write_text_preserving_line_endings(ofpath, data)

def parse_ev_scripts(ifdir, ofdir, mode):
    commands = {}
    if os.path.exists("commands.json"):
        print("Loading external commands reference from commands.json")
        with open("commands.json", "r") as ofobj:
            data = json.load(ofobj)
            for entry in data:
                try:
                    commands[entry["Id"]] = entry["Name"]
                except KeyError:
                    print("Unable to load commands.json, missing either Id or Name key. Defaulting to known commands")


    if mode == "bundle":
        with open(ifdir, "rb") as ifobj:

            bundle = UnityPy.load(ifdir)

            for obj in bundle.objects:
                if obj.type.name == "MonoBehaviour":
                    try:
                        data = obj.read()
                        if obj.serialized_type.nodes:
                            tree = obj.read_typetree()
                            compiledScripts = parse_ev_script(tree, commands, name=data.name)
                            write_ev_script(ofdir, data.name, compiledScripts)
                    except Exception as exc:
                        print(exc)
                        print("Failed to unpack: {}".format(obj))
    elif mode == "yaml":
        print("Running in YAML mode")
        for filename in os.listdir(ifdir):
            file_path = os.path.join(ifdir, filename)
            if not file_path.endswith(".asset"):
                # NO meta here
                continue
            with open(file_path, 'r') as ifobj:
                try:
                    decoded_yaml = decode_unity_yaml(ifobj)
                    bundle = yaml.safe_load(decoded_yaml)
                    tree = bundle["MonoBehaviour"]
                    compiledScripts = parse_ev_script(tree, commands)
                    write_ev_script(ofdir, tree["m_Name"], compiledScripts)
                except Exception as exc:
                        print(exc)
                        print("Failed to unpack: {}".format(file_path))
    else:
        raise ValueError(f"'{mode}' is an Invalid mode. Must be 'yaml' or 'bundle'.")

def main():
    parser = ArgumentParser()
    parser.add_argument("-i", "--input", dest='ifpath', action='store', default="Dpr/ev_script")
    parser.add_argument("-o", "--output", dest='ofdir', action='store', default="parsed")
    parser.add_argument("-m", "--mode", dest='mode', action='store', default="bundle") # yaml is the other option
    
    vargs = parser.parse_args()
    parse_ev_scripts(vargs.ifpath, vargs.ofdir, vargs.mode)

if __name__ == "__main__":
    try:
        main()
        input("Press Enter to Exit...")
    except Exception as exc:
        print(exc)
        input("Press Enter to Exit...")